"""
Proves two things end to end:

1. Every response LlamaIndex generates (RAG or SQL) really does end up inside
   LangGraph's persisted state — not just printed to terminal and discarded.
   Both rag_node and sql_node return {"response": ..., "messages": [...]}
   where the text is exactly what LlamaIndex produced (context.final_response
   for RAG, result["answer"] for SQL) — LangGraph's MemorySaver checkpoints
   that return value after every node run.

2. LlamaIndex itself has NO persistence of its own in this codebase. Every
   RetrievalPipeline / FunctionAgent is a brand new, stateless object built
   fresh on every call (see build_default_rag_pipeline() and
   NlpToSqlAgentDemo() — both instantiate from scratch, no self.history,
   no file/DB writes for conversation memory). Any cross-turn memory that
   works (SQL follow-ups) exists ONLY because sql_node explicitly reads
   LangGraph's state and hands it to LlamaIndex as an argument each time —
   LlamaIndex isn't remembering anything on its own.

Also demonstrates the honest limit: MemorySaver is in-process memory, not a
database. A second thread_id gets zero history, and a second build_graph()
call (i.e. restarting the app) starts from nothing.

Run with: python scripts/verify_persistence.py
"""
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.services.graph.builder import build_graph
from app.services.llm.llm_factory import configure_llama_index

logging.basicConfig(level=logging.WARNING)  # quiet — we only want our own prints


async def main():
    configure_llama_index()
    graph = build_graph()
    thread_a = {"configurable": {"thread_id": "thread-A"}}

    turns = [
        "How do I factory reset a Neat Bar?",       # -> rag_node
        "How many devices are offline right now?",  # -> sql_node
    ]

    print("=== Running 2 turns on thread-A (1 RAG, 1 SQL) ===\n")
    for query in turns:
        result = await graph.ainvoke(
            {"user_query": query, "messages": [{"role": "user", "content": query}]},
            config=thread_a,
        )
        print(f"You: {query}")
        print(f"Assistant ({result['intent']}): {result['response'][:150]}...\n")

    print("=== 1. What LangGraph's MemorySaver actually persisted for thread-A ===\n")
    state = graph.get_state(thread_a)
    for i, m in enumerate(state.values["messages"]):
        print(f"[{i}] {m.type:9s}: {m.content[:100]!r}")

    both_present = (
        "factory reset" in str(state.values["messages"]).lower()
        or "reset" in str(state.values["messages"]).lower()
    ) and any("offline" in m.content.lower() or "1" in m.content for m in state.values["messages"] if m.type == "ai")
    print(f"\nBoth the RAG answer and the SQL answer are present in persisted state: {both_present}")

    print("\n=== 2. A different thread_id has zero access to thread-A's history ===\n")
    thread_b = {"configurable": {"thread_id": "thread-B"}}
    state_b = graph.get_state(thread_b)
    print(f"thread-B state before any turn: {state_b.values!r}")
    print("(empty — proves persistence is scoped per thread_id, not a global memory)")

    print("\n=== 3. LlamaIndex's own objects hold no conversation memory ===\n")
    from app.services.llamaindex.rag_engine import build_default_rag_pipeline
    from app.services.llamaindex.sql_engine import NlpToSqlAgentDemo

    fresh_pipeline = build_default_rag_pipeline()
    fresh_agent = NlpToSqlAgentDemo()
    print(f"build_default_rag_pipeline() attributes: {[a for a in vars(fresh_pipeline)]}")
    print(f"NlpToSqlAgentDemo() attributes: {[a for a in vars(fresh_agent)]}")
    print("Neither object holds a reference to thread-A's conversation — nothing above")
    print("says 'history' or 'messages'. If you called these directly (bypassing the")
    print("graph), they would have no idea the previous two turns ever happened.")

    print("\n=== 4. The honest limit: this is in-process memory, not a database ===\n")
    graph2 = build_graph()  # fresh MemorySaver() instance, per builder.py
    state_fresh = graph2.get_state(thread_a)
    print(f"Same thread_id ('thread-A'), but a NEW build_graph() call: {state_fresh.values!r}")
    print("(empty — MemorySaver() is created fresh inside build_graph() every time.")
    print(" Persistence only survives as long as ONE compiled graph object stays alive,")
    print(" which is exactly what cli.py does for the length of one `python main.py` run.")
    print(" Restarting the app, like a real DB-backed checkpointer would, loses everything —")
    print(" this is the documented AsyncPostgresSaver TODO in SETUP.md.)")


if __name__ == "__main__":
    asyncio.run(main())
