"""
Terminal test harness for the F8 Conversational AI POC.

Drives the LangGraph graph with graph.astream(..., stream_mode="values") so
routing (intent) and the final response are both visible as they land,
proving the LangGraph orchestration + LlamaIndex node internals work
end-to-end with streamed terminal output and multi-turn memory.
"""
import asyncio
import logging

from app.services.graph.builder import build_graph
from app.services.llm.llm_factory import configure_llama_index

logger = logging.getLogger(__name__)

THREAD_ID = "cli-session"


async def run_terminal_app():
    configure_llama_index()
    graph = build_graph()
    config = {"configurable": {"thread_id": THREAD_ID}}

    print("F8 Conversational AI POC — LangGraph orchestrator + LlamaIndex components")
    print("Type a question (RAG or SQL/analytics). Ctrl+C to exit.\n")

    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not query:
            continue

        inputs = {
            "user_query": query,
            "messages": [{"role": "user", "content": query}],
        }

        seen_intent = False
        final_response = None

        try:
            async for event in graph.astream(inputs, config=config, stream_mode="values"):
                intent = event.get("intent")
                if intent and not seen_intent:
                    print(f"[routed to: {intent}]")
                    seen_intent = True

                if event.get("response"):
                    final_response = event["response"]
        except Exception as e:
            logger.error(f"Graph run failed: {e}", exc_info=True)
            print(f"Assistant: (error) {e}\n")
            continue

        print(f"Assistant: {final_response or '(no response)'}\n")


def main():
    asyncio.run(run_terminal_app())
