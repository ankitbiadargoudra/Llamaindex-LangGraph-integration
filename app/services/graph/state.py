"""
Shared state that flows through every node in the conversational graph.
"""
from typing import Annotated, List

from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class ConversationState(TypedDict):
    messages: Annotated[List, add_messages]
    user_query: str
    intent: str
    response: str
