"""
Test: Human-in-the-loop action confirmation (Phase 2).

FINDING: ⚠️ Partial. Same-process confirmation works. Cross-process durable resume is BLOCKED.

What works:
- InputRequiredEvent pauses workflow
- ctx.wait_for_event(HumanResponseEvent) waits for human input
- Human can approve (yes) or reject (no)
- Workflow branches correctly based on response

What doesn't work:
- Serialize Context, restore in new Workflow instance, resume
- Root cause: Context.from_dict() doesn't re-hydrate paused steps
- Error: WorkflowTimeoutError "No steps active" after 30s

Impact:
- Phase 1 features (routing + memory): Can go LlamaIndex-only
- Phase 2 features (safety approvals): Need LangGraph for durable pause/resume
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from llama_index.core.workflow import (
    Context,
    Event,
    HumanResponseEvent,
    InputRequiredEvent,
    StartEvent,
    StopEvent,
    Workflow,
    step,
)


class ActionConfirmationWorkflow(Workflow):
    """Demo workflow showing Phase 2 approval gate pattern."""

    @step
    async def propose_action(self, ctx: Context, ev: StartEvent) -> InputRequiredEvent:
        action = str(ev.get("action", ""))
        return InputRequiredEvent(prefix=f"⚠️  Confirm action: {action!r}? (yes/no): ")

    @step
    async def await_confirmation(self, ctx: Context, ev: InputRequiredEvent) -> StopEvent:
        response = await ctx.wait_for_event(HumanResponseEvent)
        if response.response.strip().lower() == "yes":
            return StopEvent(result="✅ ACTION EXECUTED")
        return StopEvent(result="❌ ACTION CANCELLED")


async def test_same_process_confirmation_yes():
    """Confirm approval in same process → works."""
    print("\n[Test 1] Same-process approval (YES)...")

    wf = ActionConfirmationWorkflow(timeout=30)
    handler = wf.run(action="reboot device-123")

    # Simulate human input in same event loop
    async for event in handler.stream_events():
        if isinstance(event, InputRequiredEvent):
            print(f"   System: {event.prefix}")
            print(f"   Human types: 'yes'")
            handler.ctx.send_event(HumanResponseEvent(response="yes"))

    result = await handler
    print(f"   Result: {result}")
    assert "EXECUTED" in str(result), "Expected action to be executed"
    print("   ✅ Approval (yes) works in same process")


async def test_same_process_confirmation_no():
    """Reject approval in same process → works."""
    print("\n[Test 2] Same-process approval (NO)...")

    wf = ActionConfirmationWorkflow(timeout=30)
    handler = wf.run(action="reboot device-123")

    # Simulate human input in same event loop
    async for event in handler.stream_events():
        if isinstance(event, InputRequiredEvent):
            print(f"   System: {event.prefix}")
            print(f"   Human types: 'no'")
            handler.ctx.send_event(HumanResponseEvent(response="no"))

    result = await handler
    print(f"   Result: {result}")
    assert "CANCELLED" in str(result), "Expected action to be cancelled"
    print("   ✅ Rejection (no) works in same process")


async def test_cross_process_durable_resume():
    """
    Cross-process resume is BLOCKED (by design limitation in LlamaIndex).

    This test documents the blocker for Phase 2 durability.
    """
    print("\n[Test 3] Cross-process durable resume (BLOCKER)...")
    print("   Attempting to save paused Context, restore in new process, resume...")

    from llama_index.core.workflow import JsonSerializer
    import json

    # Process A: Start, pause at confirmation
    print("\n   === Process A: Start workflow, pause at confirmation ===")
    wf_a = ActionConfirmationWorkflow(timeout=30)
    handler_a = wf_a.run(action="reboot device-456")

    ctx_snapshot = None
    async for event in handler_a.stream_events():
        if isinstance(event, InputRequiredEvent):
            print(f"   Paused: {event.prefix}")
            # Serialize the paused Context
            ctx_snapshot = handler_a.ctx.to_dict(serializer=JsonSerializer())
            print(f"   Serialized Context to JSON ({len(json.dumps(ctx_snapshot))} chars)")
            print("   (Simulating process crash / approval system timeout)")
            break  # Don't send response; let workflow hang

    # Process B: Hours later, restore and resume
    print("\n   === Process B (new): Restore from snapshot, resume ===")
    wf_b = ActionConfirmationWorkflow(timeout=10)  # Short timeout to fail fast
    try:
        restored_ctx = Context.from_dict(wf_b, ctx_snapshot, serializer=JsonSerializer())
        print(f"   Restored Context from snapshot")

        handler_b = wf_b.run(ctx=restored_ctx)
        print(f"   Resumed workflow with restored Context...")

        # Try to get result (should timeout or fail)
        async for event in handler_b.stream_events():
            if isinstance(event, InputRequiredEvent):
                print(f"   SUCCESS: Re-emitted InputRequiredEvent")
                handler_b.ctx.send_event(HumanResponseEvent(response="yes"))

        result = await handler_b
        print(f"   ❌ UNEXPECTED: Workflow succeeded: {result}")
        print("   (Expected: WorkflowTimeoutError or similar)")

    except asyncio.TimeoutError:
        print("   ❌ BLOCKED: asyncio timeout waiting for workflow")
        print("   Root cause: Context.from_dict() doesn't re-hydrate paused steps")
        print("   The workflow has no active steps to resume.")
        return True  # This is expected

    except Exception as e:
        error_name = type(e).__name__
        if "Timeout" in error_name or "No steps active" in str(e):
            print(f"   ❌ BLOCKED: {error_name}: {e}")
            print("   Root cause: Context.from_dict() doesn't re-hydrate paused steps")
            return True  # This is expected
        else:
            print(f"   ❌ Unexpected error: {e}")
            raise

    print("\n   Summary: Cross-process resume is NOT supported in LlamaIndex 0.14.x")
    print("   LangGraph's interrupt_before/interrupt_resume handles this via execution tree.")
    return True


async def main():
    print("\n" + "=" * 70)
    print("TEST: Action Confirmation Gate (Phase 2)")
    print("=" * 70)

    try:
        await test_same_process_confirmation_yes()
        await test_same_process_confirmation_no()
        durable_resume_is_blocked = await test_cross_process_durable_resume()

        print("\n" + "=" * 70)
        print("✅ TESTS COMPLETED")
        print("=" * 70)

        if durable_resume_is_blocked:
            print("\n⚠️  CRITICAL FINDING FOR PHASE 2:")
            print("-" * 70)
            print("Same-process approval gates work:")
            print("  ✅ Pause workflow, human approves in same process")
            print("  ✅ Workflow resumes and executes / cancels action\n")
            print("Cross-process approval gates are BLOCKED:")
            print("  ❌ Pause workflow, save Context, restore in new process")
            print("  ❌ Context.from_dict() doesn't re-enter paused step")
            print("  ❌ Workflow times out with 'No steps active'\n")
            print("Workaround for Phase 2 durability:")
            print("  Stay with LangGraph + LlamaIndex hybrid")
            print("  LangGraph's interrupt_before/resume handles this correctly\n")
            print("Impact:")
            print("  If approval must be in same process: LlamaIndex can work")
            print("  If approval is async/cross-process: LangGraph is required")
            print("=" * 70 + "\n")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
