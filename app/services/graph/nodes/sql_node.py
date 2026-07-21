"""
Node: handles SQL/analytics-classified queries via the LlamaIndex NL-to-SQL
agent in app.services.llamaindex.sql_engine.
"""
import logging

from llama_index.core.base.llms.types import ChatMessage, MessageRole

from app.services.llamaindex.sql_engine import NlpToSqlAgentDemo

logger = logging.getLogger(__name__)

_ROLE_MAP = {"human": MessageRole.USER, "ai": MessageRole.ASSISTANT}


def _to_llama_chat_history(messages):
    """Converts LangGraph's accumulated messages (langchain BaseMessage
    objects) into llama_index ChatMessage objects, so the SQL agent can
    resolve follow-ups ("and which room is it in?") against prior turns."""
    return [
        ChatMessage(role=_ROLE_MAP.get(m.type, MessageRole.USER), content=m.content)
        for m in messages
    ]


async def sql_node(state):
    query = state["user_query"]
    logger.info("sql_node handling query=%r", query)

    # state["messages"] already includes this turn's user message (appended
    # by the add_messages reducer before this node runs) — drop it since it
    # becomes the agent's user_msg, not history.
    chat_history = _to_llama_chat_history(state.get("messages", [])[:-1])

    agent = NlpToSqlAgentDemo()
    result = await agent.run(query, chat_history=chat_history)
    response = result["answer"]

    return {
        "response": response,
        "messages": [{"role": "assistant", "content": response}],
    }
