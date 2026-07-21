"""
Test: Query routing to 3 paths works cleanly.

FINDING: ✅ Production-ready. LlamaIndex Workflow event branching handles this well.

Each query is classified and routed to the matching handler via type union returns.
This is the same engine that powers FunctionAgent internally.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from llamaindex_completely.app.workflow import ConversationalAIWorkflow


async def test_routing_rag_query():
    """Query with RAG keywords → handle_rag step."""
    wf = ConversationalAIWorkflow(timeout=30)
    result = await wf.run(query="How do I reset a Neat Bar?")
    print(f"RAG Query Result: {result}")
    assert "[RAG]" in str(result), "Expected RAG step output"
    print("✅ RAG routing works")


async def test_routing_sql_query():
    """Query with SQL keywords → handle_sql step."""
    wf = ConversationalAIWorkflow(timeout=30)
    result = await wf.run(query="How many devices are offline?")
    print(f"SQL Query Result: {result}")
    assert "[SQL]" in str(result), "Expected SQL step output"
    print("✅ SQL routing works")


async def test_routing_other_query():
    """Query with no specific keywords → handle_other step."""
    wf = ConversationalAIWorkflow(timeout=30)
    result = await wf.run(query="hello there")
    print(f"Other Query Result: {result}")
    assert "[OTHER]" in str(result), "Expected OTHER step output"
    print("✅ Other routing works")


async def main():
    print("\n" + "=" * 70)
    print("TEST: 3-Path Query Routing")
    print("=" * 70 + "\n")

    try:
        await test_routing_rag_query()
        await test_routing_sql_query()
        await test_routing_other_query()

        print("\n" + "=" * 70)
        print("✅ ALL ROUTING TESTS PASSED")
        print("=" * 70)
        print("\nFINDING: LlamaIndex Workflow cleanly handles 3-path branching.")
        print("Status: Production-ready for query classification and routing.\n")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
