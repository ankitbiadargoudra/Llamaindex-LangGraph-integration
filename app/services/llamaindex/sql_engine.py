"""
NLP-to-SQL Database Agent
==========================
Uses LlamaIndex's FunctionAgent (workflow-based function-calling agent) to
interact with the AV device-intelligence database (devices / rooms / events
— mirrors the platform's real PostgreSQL schema, see SAD Section 5.4),
discover schemas, execute queries, and return synthesized analysis. Requires
a function-calling-capable LLM (Gemini/Groq/OpenRouter qualify; MockLLM does
not, so this path needs a real API key).

get_database() connects to a real database via DATABASE_URL when set
(sqlite:///./data/devices.db by default — built by scripts/build_device_db.py),
otherwise falls back to an in-memory SQLite MockDatabase with the same
schema and seed data, so the agent is runnable out of the box either way.

GraphRAG features are omitted per target specifications.
"""

import json
import logging
import re
import sqlite3
from typing import Any, Dict, List, Optional

from llama_index.core import Settings
from llama_index.core.agent.workflow import FunctionAgent
from llama_index.core.tools import FunctionTool

from app.config.settings import settings
from app.services.llm.llm_factory import configure_llama_index
from app.services.llamaindex.device_seed_data import populate as populate_device_seed_data

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# SQL Execution Security & Collector
# ---------------------------------------------------------------------------
def assert_select_only(sql_query: str):
    """
    Ensures that only SELECT queries are executed to prevent DDL/DML injection.
    """
    clean_query = re.sub(r'--.*?\n', '', sql_query)  # Strip single-line comments
    clean_query = re.sub(r'/\*.*?\*/', '', clean_query, flags=re.DOTALL)  # Strip multi-line comments
    clean_query = clean_query.strip().lower()

    if not clean_query.startswith("select") and not clean_query.startswith("with"):
        raise ValueError("Only SELECT or WITH queries are permitted.")

    forbidden_words = ["insert", "update", "delete", "drop", "alter", "create", "truncate", "grant", "replace"]
    for word in forbidden_words:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, clean_query):
            raise ValueError(f"Forbidden keyword '{word}' detected in SQL query.")


class SqlExecutionCollector:
    """
    Logs and collects executed SQL statements, returned rows, and error states.
    """

    def __init__(self):
        self.executions: List[Dict[str, Any]] = []
        self.last_sql: Optional[str] = None
        self.all_rows: List[Dict[str, Any]] = []
        self.total_row_count: int = 0

    def record(self, sql: str, rows: List[Dict[str, Any]], error: Optional[str] = None):
        self.last_sql = sql
        self.executions.append({
            "sql": sql,
            "row_count": len(rows),
            "rows": rows[:5],
            "error": error,
        })
        if not error:
            self.all_rows.extend(rows)
            self.total_row_count += len(rows)


# ---------------------------------------------------------------------------
# Database Session Managers
# ---------------------------------------------------------------------------
class MockDatabase:
    """
    In-memory SQLite database with the same devices/rooms/events schema and
    seed data as the persistent DB scripts/build_device_db.py builds. Used
    when DATABASE_URL is not configured, so the agent has something to query
    either way.
    """

    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        populate_device_seed_data(self.conn)

    def execute_select(self, sql_query: str) -> List[Dict[str, Any]]:
        assert_select_only(sql_query)
        cursor = self.conn.cursor()
        cursor.execute(sql_query)
        return [dict(row) for row in cursor.fetchall()]


class SqlAlchemyDatabase:
    """
    Real-database backend, used when settings.database_url is configured.
    Exposes the same execute_select() interface as MockDatabase so
    SqlAgentTools does not need to change based on which backend is active.
    """

    def __init__(self, database_url: str):
        from sqlalchemy import create_engine, text

        self._text = text
        self.engine = create_engine(database_url)

    def execute_select(self, sql_query: str) -> List[Dict[str, Any]]:
        assert_select_only(sql_query)
        with self.engine.connect() as conn:
            result = conn.execute(self._text(sql_query))
            return [dict(row) for row in result.mappings()]


def get_database():
    """
    Returns a real DB connection when DATABASE_URL is set (by default,
    sqlite:///./data/devices.db — run scripts/build_device_db.py to create
    it), otherwise the in-memory SQLite MockDatabase with the same schema.
    """
    if settings.database_url:
        logger.info("DATABASE_URL is set — connecting to real database.")
        return SqlAlchemyDatabase(settings.database_url)

    logger.warning("DATABASE_URL not set — using in-memory SQLite MockDatabase demo data.")
    return MockDatabase()


# ---------------------------------------------------------------------------
# Agent Tool Definitions
# ---------------------------------------------------------------------------
class SqlAgentTools:
    """
    Exposes SQL tools to the LlamaIndex FunctionCallingAgent.
    """

    def __init__(self, db, collector: SqlExecutionCollector):
        self.db = db
        self.collector = collector

        # Mirrors the real PostgreSQL schema (SAD Section 5.4), trimmed to
        # SQLite-friendly types. See app/services/llamaindex/device_seed_data.py.
        self.registry = {
            "devices": {
                "description": "The canonical AV device record — one row per physical device, keyed by MAC address. Current status, firmware, and which room it lives in.",
                "columns": [
                    {"name": "mac_address", "type": "TEXT", "desc": "Primary key. Unique device identifier, e.g. 'AA:BB:01:00:00:01'"},
                    {"name": "model", "type": "TEXT", "desc": "Device model, e.g. 'Neat Bar Gen 2', 'Poly Studio X50', 'Crestron TSW-1070'"},
                    {"name": "manufacturer", "type": "TEXT", "desc": "'Neat', 'Poly', or 'Crestron'"},
                    {"name": "device_class", "type": "TEXT", "desc": "'video_bar', 'scheduler', 'controller', 'speakerphone', or 'display'"},
                    {"name": "room_id", "type": "TEXT", "desc": "Foreign key -> rooms.room_id"},
                    {"name": "status", "type": "TEXT", "desc": "Current status: 'online', 'offline', 'error', or 'degraded'"},
                    {"name": "last_seen", "type": "TEXT", "desc": "ISO 8601 timestamp of the last successful poll"},
                    {"name": "firmware_version", "type": "TEXT", "desc": "Firmware currently running on the device"},
                    {"name": "baseline_firmware_version", "type": "TEXT", "desc": "Target/expected firmware version. If different from firmware_version, the device is below baseline"},
                    {"name": "risk_score", "type": "INTEGER", "desc": "0-100 risk score, higher = more urgent attention needed"},
                ],
            },
            "rooms": {
                "description": "Conference room directory. Every device belongs to exactly one room.",
                "columns": [
                    {"name": "room_id", "type": "TEXT", "desc": "Primary key, e.g. 'room-3b', 'boardroom-a'"},
                    {"name": "name", "type": "TEXT", "desc": "Human-readable room name, e.g. 'Room 3B', 'Boardroom A'"},
                    {"name": "site_id", "type": "TEXT", "desc": "Site identifier, e.g. 'boise-hq'"},
                    {"name": "building", "type": "TEXT", "desc": "Building code, e.g. 'HQ-1'"},
                    {"name": "floor", "type": "TEXT", "desc": "Floor number as text"},
                    {"name": "room_type", "type": "TEXT", "desc": "'standard', 'vip', or 'huddle'"},
                ],
            },
            "events": {
                "description": "Audit trail of drift detections, self-healing actions, and reboots — one row per event. This is what 'what happened' and 'how many times has X drifted' questions query.",
                "columns": [
                    {"name": "event_id", "type": "TEXT", "desc": "Primary key"},
                    {"name": "device_mac", "type": "TEXT", "desc": "Foreign key -> devices.mac_address"},
                    {"name": "event_type", "type": "TEXT", "desc": "'drift_detected', 'heal_failed', or 'reboot'"},
                    {"name": "field_name", "type": "TEXT", "desc": "Which config field drifted, e.g. 'ntp_server', 'firmware_version' (nullable — not all events are field-level)"},
                    {"name": "before_value", "type": "TEXT", "desc": "Value before the event (nullable)"},
                    {"name": "after_value", "type": "TEXT", "desc": "Value after the event, or the corrected value if healed (nullable)"},
                    {"name": "outcome", "type": "TEXT", "desc": "'healed', 'skipped', 'human_required', 'failed', or 'resolved'"},
                    {"name": "servicenow_ticket_id", "type": "TEXT", "desc": "ServiceNow ticket number if one was raised (nullable)"},
                    {"name": "created_at", "type": "TEXT", "desc": "ISO 8601 timestamp of the event"},
                ],
            },
        }

    def execute_sql_query(self, sql: str) -> str:
        """
        Executes a SQL SELECT query against the active database.
        Always double quote column names (e.g. SELECT "State_UT", "Stunting_2021" FROM state_health_metrics).
        """
        try:
            rows = self.db.execute_select(sql)
            self.collector.record(sql, rows)

            if not rows:
                return "Query executed successfully, but returned 0 rows."

            return json.dumps(rows[:50], indent=2)
        except Exception as e:
            self.collector.record(sql, [], error=str(e))
            return f"Database Error: {e}\nPlease verify the column names and table schema before retrying."

    def list_available_tables(self) -> str:
        """
        Lists all tables available in the database with their high-level descriptions.
        """
        lines = []
        for name, info in self.registry.items():
            lines.append(f"Table: {name} | Description: {info['description']}")
        return "\n".join(lines)

    def get_table_schema(self, table_name: str) -> str:
        """
        Returns the detailed column schema and data types for a given table name.
        """
        if table_name not in self.registry:
            return f"Table '{table_name}' does not exist in registry."

        columns = self.registry[table_name]["columns"]
        col_strs = [f'"{c["name"]}" {c["type"]} -- {c["desc"]}' for c in columns]
        return (
            f"Table Name: {table_name}\n"
            f"Description: {self.registry[table_name]['description']}\n"
            f"Columns:\n  " + "\n  ".join(col_strs)
        )

    def search_schema_descriptions(self, query: str) -> str:
        """
        Performs semantic lookup on table descriptions to match keywords to relevant tables.
        """
        query_clean = query.lower()
        matches = []
        for name, info in self.registry.items():
            if name in query_clean or any(word in info["description"].lower() for word in query_clean.split()):
                matches.append(f"Table: {name} | Description: {info['description']}")

        if not matches:
            return "No matching tables found. Try listing all tables."
        return "\n".join(matches)

    def get_tools(self) -> List[FunctionTool]:
        return [
            FunctionTool.from_defaults(fn=self.execute_sql_query),
            FunctionTool.from_defaults(fn=self.list_available_tables),
            FunctionTool.from_defaults(fn=self.get_table_schema),
            FunctionTool.from_defaults(fn=self.search_schema_descriptions),
        ]


# ---------------------------------------------------------------------------
# System Prompt — AV Device Intelligence Database Agent
# ---------------------------------------------------------------------------
SYSTEM_PROMPT_TEMPLATE = """You are an expert Data Analyst for Micron's AV Device Intelligence Platform.
Your goal is to answer the user's question by analyzing data from the platform's device database
(devices, rooms, and events — conference-room AV hardware: Neat, Poly, and Crestron devices).

You have access to the following tables that were initially discovered as relevant to the user's question:
{initial_tables}

INITIAL SCHEMAS:
{schema_desc}

Follow these strictly enforced rules:
1. Determine if the user's query actually requires tabular/numeric data. If it does not, skip SQL generation entirely and return exactly "No tabular data required."
2. If data is needed, review the schemas of the initially provided tables.
3. If the tables are insufficient to answer the query, use the `search_schema_descriptions` tool to perform a semantic hybrid search and discover the most relevant tables (e.g. a question about a specific room needs the `rooms` table joined to `devices`; a question about history/drift needs `events`).
4. Use `get_table_schema` to learn the exact columns of the discovered tables before writing a SQL query. (Alternatively, use `list_available_tables` if you need to browse everything).
5. Once you know the correct tables and columns, formulate a `SELECT` query and execute it using the `execute_sql_query` tool. Join `devices` to `rooms` via `devices.room_id = rooms.room_id`, and to `events` via `events.device_mac = devices.mac_address`.
6. You can execute multiple SQL queries if you need to gather data from multiple tables separately and synthesize the results.
7. Analyze the results. If a database error occurs (e.g., missing column), correct the SQL and retry.
8. If a query returns 0 rows, do NOT conclude the data is missing until you have retried with the text-matching rules below.
9. Return a final response containing:
   - A clear, natural language analysis of the data answering the user's question.
   - The authoritative raw data formatted as a Markdown table (if applicable).
   - The exact SQL query (or queries) you executed to get the data, enclosed in ```sql blocks.

IMPORTANT: Do not attempt to use INSERT, UPDATE, DELETE, DROP, or DDL. Only SELECT is allowed.

CRITICAL – IDENTIFIERS & NULLS:
1. Column names are case-sensitive. You MUST double-quote all column names exactly as they appear in the schema (e.g., SELECT "model", "status" FROM devices).
2. `ORDER BY column DESC` can put `NULL` values at the top depending on the database. When sorting to find the "highest" or "top" values (e.g. by risk_score), append `NULLS LAST` to your ORDER BY clause (e.g., `ORDER BY "risk_score" DESC NULLS LAST`), or explicitly filter with `WHERE "risk_score" IS NOT NULL`.

CRITICAL – TEXT MATCHING (room names, models, manufacturers, statuses):
Room and device names can be typed with inconsistent casing or spacing by the user (e.g. "room 3b" vs "Room 3B").

1. ALWAYS normalize text dimensions in filters, GROUP BY, and JOIN conditions:
     LOWER(TRIM("ColumnName"))
   Never compare raw text columns directly (e.g. avoid WHERE "name" = 'Room 3B').
2. Prefer exact match on normalized text:
     LOWER(TRIM("name")) = LOWER(TRIM('Room 3B'))
3. Avoid overly broad partial matching with LIKE '%X%' — anchor it if you must partial-match:
     LOWER(TRIM("name")) LIKE LOWER(TRIM('Room 3')) || '%'
4. ZERO-ROW RECOVERY — mandatory before reporting no data:
   a) Re-run filters using LOWER(TRIM(...)) on every text dimension in the WHERE clause.
   b) If still empty, run a small discovery query on the entity column the user asked about
      (room name, model, manufacturer, status), e.g.:
        SELECT DISTINCT "name" FROM rooms ORDER BY "name" LIMIT 25;
      Use the stored values to refine the next query.
5. Status values are exactly: 'online', 'offline', 'error', 'degraded'. Outcome values on events
   are exactly: 'healed', 'skipped', 'human_required', 'failed', 'resolved'. Match these literally
   (after LOWER/TRIM) — do not invent synonyms like 'active' or 'down'.

CRITICAL – TIME-BOUND QUESTIONS ("yesterday", "last 30 days", "this week"):
`last_seen` on devices and `created_at` on events are ISO 8601 timestamp strings
(e.g. '2026-07-18T21:05:00Z'). Compare them as text with date() / datetime() functions rather
than assuming a native date type, e.g.:
  WHERE date("created_at") = date('now', '-1 day')   -- "yesterday"
  WHERE "created_at" >= date('now', '-30 day')         -- "last 30 days"

CRITICAL – "BELOW BASELINE" / FIRMWARE COMPLIANCE QUESTIONS:
A device's firmware is below baseline when "firmware_version" != "baseline_firmware_version"
on the devices table. There is no separate firmware_inventory table in this schema — do the
comparison directly on devices.

CRITICAL – RANKING / TOP-N QUESTIONS ("highest risk", "most drift", "top 5"):
1. Ranking devices by a numeric measure (e.g. risk_score): ORDER BY the measure DESC NULLS LAST, LIMIT N.
2. "How many times has room X drifted" means: COUNT rows in events where event_type = 'drift_detected',
   joined to devices and rooms to filter by room name. Do not confuse this with COUNT(DISTINCT device_mac).
3. Never use a naked SUM/COUNT without WHERE clauses when the user named a specific room or device —
   scope the query to what was asked, don't aggregate across the whole fleet unless asked for a fleet-wide total.

Your final answer MUST state the concrete values returned by your last successful query. If all
attempts return 0 rows, say explicitly that no matching rows were found and list which normalized
filters you tried.
"""


# ---------------------------------------------------------------------------
# Agent Orchestrator
# ---------------------------------------------------------------------------
class NlpToSqlAgentDemo:
    def __init__(self):
        configure_llama_index()
        self.db = get_database()
        self.collector = SqlExecutionCollector()
        self.tools_handler = SqlAgentTools(self.db, self.collector)

    async def run(self, user_query: str, chat_history: Optional[List[Any]] = None) -> Dict[str, Any]:
        logger.info(f"Setting up NLP-to-SQL agent for query: '{user_query}'")

        initial_schema_info = self.tools_handler.get_table_schema("devices")

        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            initial_tables="devices",
            schema_desc=initial_schema_info,
        )

        llm = Settings.llm

        agent = FunctionAgent(
            tools=self.tools_handler.get_tools(),
            llm=llm,
            system_prompt=system_prompt,
            verbose=True,
        )

        logger.info("Executing agent run...")
        try:
            response = await agent.run(user_msg=user_query, chat_history=chat_history or [])
            answer = str(response)
        except Exception as e:
            logger.error(f"NL-to-SQL agent run failed: {e}")
            answer = "I encountered an error while querying the database."

        return {
            "answer": answer,
            "executed_sql": self.collector.last_sql,
            "all_executed": self.collector.executions,
            "rows_fetched_count": self.collector.total_row_count,
        }
