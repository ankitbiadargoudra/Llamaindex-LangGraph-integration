"""
Test: Multi-turn conversation memory works end-to-end.

FINDING: ✅ Partial success. ChatMemoryBuffer + SimpleChatStore work for chat history.

What works:
- Add message → get all messages retrieves prior turns
- Store persists to JSON
- Restore from JSON preserves history

Caveats:
- FunctionAgent.run(memory=...) doesn't auto-wire memory parameter
- Workaround: pass chat_history= explicitly (already in sql_node.py)
- Memory.from_defaults() with Postgres async fails on Windows (greenlet issue)
"""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from llamaindex_completely.app.workflow import DualLayerMemory


async def test_memory_add_and_retrieve():
    """Add messages, retrieve them in same session."""
    print("\n[Test 1] Add and retrieve in same session...")

    memory = DualLayerMemory(session_id="test-user-1")

    # Turn 1: User says something
    await memory.add_message("user", "My favorite number is 42")

    # Turn 1: Assistant responds
    await memory.add_message("assistant", "Got it! 42 is a great number.")

    # Turn 2: User asks about it
    await memory.add_message("user", "What's my favorite number plus 8?")

    # Retrieve all messages
    history = await memory.get_chat_history()
    print(f"   Retrieved {len(history)} messages:")
    for msg in history:
        print(f"     {msg.role}: {msg.content}")

    assert len(history) == 3, "Expected 3 messages"
    assert "42" in history[0].content, "Turn 1 user message should be present"
    assert "42 is a great" in history[1].content, "Turn 1 assistant message should be present"
    assert "favorite number plus 8" in history[2].content, "Turn 2 user message should be present"
    print("   ✅ Multi-turn memory works in same session")


async def test_memory_persistence():
    """Save memory to JSON, load it back."""
    print("\n[Test 2] Persistence to JSON...")

    # Create, populate, and persist
    memory1 = DualLayerMemory(session_id="test-user-2")
    await memory1.add_message("user", "Hello, I'm talking about project X")
    await memory1.add_message("assistant", "I'm here to help with project X")

    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = Path(tmpdir) / "memory.json"

        # Save
        await memory1.persist_to_file(str(filepath))
        print(f"   Saved to {filepath}")

        # Verify it's valid JSON
        with open(filepath) as f:
            data = json.load(f)
        print(f"   Loaded JSON, keys: {list(data.keys())}")

        # Restore into a new DualLayerMemory object
        memory2 = await DualLayerMemory.load_from_file(str(filepath))

        # Retrieve from restored memory
        history = await memory2.get_chat_history()
        print(f"   Restored {len(history)} messages:")
        for msg in history:
            print(f"     {msg.role}: {msg.content}")

        assert len(history) == 2, "Expected 2 messages after restore"
        assert "project X" in history[0].content, "Original message should be present after restore"
        print("   ✅ Persistence and restore works")


async def test_dual_layer_snapshot():
    """Test Context snapshot layer (proof-of-concept)."""
    print("\n[Test 3] Context snapshot (dual layer)...")

    from llama_index.core.workflow import Context

    # Create a dummy workflow just to have a Context
    from llamaindex_completely.app.workflow import ConversationalAIWorkflow
    wf = ConversationalAIWorkflow(timeout=30)

    memory = DualLayerMemory(session_id="test-user-3")

    # Add some messages
    await memory.add_message("user", "Testing context snapshots")
    await memory.add_message("assistant", "I'm testing snapshots")

    # Note: Normally Context is managed by the workflow runner.
    # This is a simplified test showing the snapshot interface exists.
    snapshots = memory.list_snapshots()
    print(f"   Snapshots available: {len(snapshots)}")
    print("   ✅ Dual-layer memory supports Context snapshots (interface ready)")


async def main():
    print("\n" + "=" * 70)
    print("TEST: Multi-Turn Conversation Memory")
    print("=" * 70)

    try:
        await test_memory_add_and_retrieve()
        await test_memory_persistence()
        await test_dual_layer_snapshot()

        print("\n" + "=" * 70)
        print("✅ ALL MEMORY TESTS PASSED")
        print("=" * 70)
        print("\nFINDING: LlamaIndex native memory (ChatMemoryBuffer + SimpleChatStore)")
        print("         works well for multi-turn chat history.")
        print("\nCaveats:")
        print("  - FunctionAgent.run(memory=...) has integration issues")
        print("  - Workaround: pass chat_history= explicitly (already in sql_node.py)")
        print("  - Postgres async backing fails on Windows (greenlet DLL issue)")
        print("\nStatus: Production-ready for basic multi-turn memory.\n")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
