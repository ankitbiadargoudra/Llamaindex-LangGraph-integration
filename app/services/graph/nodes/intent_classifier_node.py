"""
Node 1: classifies the user's query as a RAG question or a SQL/analytics
question. Naive keyword heuristic for now.

TODO: swap for an LLM-based classification call (via app.services.llm.llm_factory)
once real RAG/SQL content makes the routing boundary less obvious.
"""
import logging
import re

logger = logging.getLogger(__name__)

# Plural-friendly (count/counts, table/tables, ...) word-boundary keyword patterns.
# NOTE: deliberately excludes "firmware" — it's ambiguous (appears in both the
# Path A "SOP for firmware upgrades" RAG example and Path C firmware-report
# SQL queries), so a plain keyword hit would misroute one or the other.
SQL_KEYWORD_PATTERNS = [
    r"how many", r"counts?", r"totals?", r"averages?", r"highest", r"lowest",
    r"compare", r"versus", r"vs", r"percentages?", r"ranks?", r"top", r"list of",
    r"tables?", r"databases?", r"sum of", r"status", r"online", r"offline",
    r"drifted?", r"risk score", r"events?", r"history", r"happened",
]
_SQL_KEYWORD_PATTERN = re.compile(r"\b(?:" + "|".join(SQL_KEYWORD_PATTERNS) + r")\b")


def intent_classifier_node(state):
    query = state["user_query"].lower()
    intent = "sql" if _SQL_KEYWORD_PATTERN.search(query) else "rag"
    logger.info("Classified intent=%s for query=%r", intent, state["user_query"])
    return {"intent": intent}


def route_intent(state) -> str:
    """Conditional edge function — reads state["intent"] set by intent_classifier_node."""
    return "sql_node" if state["intent"] == "sql" else "rag_node"
