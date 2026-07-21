"""
Wires the 3-node conversational graph: intent_classifier_node -> rag_node OR sql_node.
Compiled with an in-memory checkpointer so multi-turn conversation state
survives across calls within the same thread_id.
"""
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from app.services.graph.nodes.intent_classifier_node import intent_classifier_node, route_intent
from app.services.graph.nodes.rag_node import rag_node
from app.services.graph.nodes.sql_node import sql_node
from app.services.graph.state import ConversationState


def build_graph():
    graph = StateGraph(ConversationState)

    graph.add_node("intent_classifier_node", intent_classifier_node)
    graph.add_node("rag_node", rag_node)
    graph.add_node("sql_node", sql_node)

    graph.set_entry_point("intent_classifier_node")
    graph.add_conditional_edges(
        "intent_classifier_node",
        route_intent,
        {"rag_node": "rag_node", "sql_node": "sql_node"},
    )
    graph.add_edge("rag_node", END)
    graph.add_edge("sql_node", END)

    return graph.compile(checkpointer=MemorySaver())
