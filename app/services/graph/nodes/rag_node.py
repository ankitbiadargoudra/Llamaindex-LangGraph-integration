"""
Node: handles RAG-classified queries via the LlamaIndex retrieval pipeline
in app.services.llamaindex.rag_engine.
"""
import logging

from app.services.llamaindex.rag_engine import build_default_rag_pipeline

logger = logging.getLogger(__name__)


async def rag_node(state):
    query = state["user_query"]
    logger.info("rag_node handling query=%r", query)
    pipeline = build_default_rag_pipeline()
    context = await pipeline.arun(query)

    return {
        "response": context.final_response,
        "messages": [{"role": "assistant", "content": context.final_response}],
    }
