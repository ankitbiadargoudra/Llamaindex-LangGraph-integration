"""
Pure LlamaIndex Workflow orchestrator for F8 Conversational AI.

Replaces LangGraph StateGraph with LlamaIndex Workflow for:
  1. Query classification & 3-path routing
  2. RAG retrieval (static documents)
  3. NL-to-SQL (live device data)
  4. Multi-turn conversation memory

Does NOT handle durable Phase 2 approval gates (known limitation — see README).
"""

import logging
from typing import Union

from llama_index.core.workflow import Context, Event, StartEvent, StopEvent, Workflow, step

logger = logging.getLogger(__name__)


# Import event types (route branches)
from .events import RagBranch, SqlBranch, OtherBranch


class ConversationalAIWorkflow(Workflow):
    """
    Main orchestration Workflow.

    Flow:
      1. classify(StartEvent) → keyword heuristic → RagBranch | SqlBranch | OtherBranch
      2. handle_rag(RagBranch) → call RetrievalPipeline → StopEvent
      3. handle_sql(SqlBranch) → call FunctionAgent (NL-to-SQL) → StopEvent
      4. handle_other(OtherBranch) → fallback response → StopEvent

    Each step receives the event emitted by the previous step and returns the next event.
    Return type union automatically routes to the next matching step (via type annotation).
    """

    @step
    def classify(self, ev: StartEvent) -> Union[RagBranch, SqlBranch, OtherBranch]:
        """
        Step 1: Classify query intent via keyword heuristic.

        Mimics the current LangGraph intent_classifier_node logic.
        """
        query = str(ev.get("query", "")).lower()

        # SQL keywords → route to SQL node
        sql_keywords = {"how many", "count", "total", "what's", "status", "list", "show"}
        if any(kw in query for kw in sql_keywords):
            reasoning = f"Detected SQL keywords in query: {query[:50]}"
            logger.info(f"[classify] Routing to SQL: {reasoning}")
            return SqlBranch(query=str(ev.get("query")), reasoning=reasoning)

        # RAG keywords → route to RAG node
        rag_keywords = {"how", "what", "why", "tell", "explain", "sop", "guide", "reset", "troubleshoot"}
        if any(kw in query for kw in rag_keywords):
            reasoning = f"Detected RAG keywords in query: {query[:50]}"
            logger.info(f"[classify] Routing to RAG: {reasoning}")
            return RagBranch(query=str(ev.get("query")), reasoning=reasoning)

        # Default: fallback to "other" handler
        reasoning = "No specific keywords matched; falling back to general response"
        logger.info(f"[classify] Routing to Other: {reasoning}")
        return OtherBranch(query=str(ev.get("query")), reasoning=reasoning)

    @step
    async def handle_rag(self, ev: RagBranch) -> StopEvent:
        """
        Step 2a: Handle RAG (Retrieval-Augmented Generation) queries.

        Calls the RetrievalPipeline (5-step: reformulate, hybrid retrieval, rerank, table catalog, synthesize).
        Same logic as current app/services/graph/nodes/rag_node.py.
        """
        from app.services.llamaindex.rag_engine import build_default_rag_pipeline

        logger.info(f"[handle_rag] Processing query: {ev.query}")

        try:
            pipeline = build_default_rag_pipeline()
            context = await pipeline.arun(ev.query)
            logger.info(f"[handle_rag] Pipeline returned: {context[:100]}")
            return StopEvent(result=f"[RAG] {context}")
        except Exception as e:
            logger.error(f"[handle_rag] Error: {e}")
            return StopEvent(result=f"[RAG] Error processing query: {str(e)}")

    @step
    async def handle_sql(self, ev: SqlBranch) -> StopEvent:
        """
        Step 2b: Handle NL-to-SQL queries.

        Calls FunctionAgent (NL-to-SQL agent that selects table, generates SQL, executes).
        Same logic as current app/services/graph/nodes/sql_node.py.
        """
        from app.services.llamaindex.sql_engine import NlpToSqlAgentDemo

        logger.info(f"[handle_sql] Processing query: {ev.query}")

        try:
            agent = NlpToSqlAgentDemo()
            response = await agent.run(ev.query)
            logger.info(f"[handle_sql] Agent returned: {response[:100]}")
            return StopEvent(result=f"[SQL] {response}")
        except Exception as e:
            logger.error(f"[handle_sql] Error: {e}")
            return StopEvent(result=f"[SQL] Error processing query: {str(e)}")

    @step
    def handle_other(self, ev: OtherBranch) -> StopEvent:
        """
        Step 2c: Fallback handler for queries that don't match RAG or SQL patterns.

        Returns a generic helpful message.
        """
        logger.info(f"[handle_other] Processing query: {ev.query}")

        response = (
            f"I'm not sure how to answer '{ev.query}' directly. "
            f"Try asking about device documentation (RAG), "
            f"device status (SQL), or provide more context."
        )
        return StopEvent(result=f"[OTHER] {response}")
