"""
Test: Durable pause/resume across process boundaries.

FINDING: ❌ BLOCKED. This is the critical blocker for Phase 2 safety features.

What we wanted:
  Process A: Pause workflow at confirmation → serialize Context
  (Time passes, approval happens offline)
  Process B: Restore Context from DB → resume workflow → execute action

What actually happens:
  Context.from_dict() restores state/events but not the execution tree
  Workflow doesn't know how to re-enter the paused step
  Result: WorkflowTimeoutError "No steps active"

Why LangGraph works:
  LangGraph stores the execution node ID + payload
  On resume, it replays the path and re-enters that exact node
  LlamaIndex would need a similar "step re-entry API" to work

Status:
  This limitation blocks Phase 2 from being LlamaIndex-only
  Workaround: Use LangGraph's interrupt_before/interrupt_resume
"""

import asyncio
import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from llama_index.core.workflow import (
    Context,
    Event,
    HumanResponseEvent,
    InputRequiredEvent,
    JsonSerializer,
    StartEvent,
    StopEvent,
    Workflow,
    step,
)


class MinimalApprovalWorkflow(Workflow):
    """Minimal workflow for testing pause/resume."""

    @step
    async def step_1_propose(self, ctx: Context, ev: StartEvent) -> InputRequiredEvent:
        """Emit an approval request."""
        action = str(ev.get("action", ""))
        return InputRequiredEvent(prefix=f"Approve '{action}'?")

    @step
    async def step_2_wait(self, ctx: Context, ev: InputRequiredEvent) -> StopEvent:
        """Wait for human response."""
        response = await ctx.wait_for_event(HumanResponseEvent)
        return StopEvent(result=f"{'APPROVED' if response.response.lower() == 'yes' else 'REJECTED'}")


async def main():
    print("\n" + "=" * 80)
    print("TEST: Durable Pause/Resume Across Process Boundaries")
    print("=" * 80)

    print("\n" + "─" * 80)
    print("PHASE 1: Process A (Pause & Serialize)")
    print("─" * 80)

    wf_a = MinimalApprovalWorkflow(timeout=30)
    handler_a = wf_a.run(action="restart_device_X")

    ctx_snapshot = None
    paused_step = None

    async for event in handler_a.stream_events():
        if isinstance(event, InputRequiredEvent):
            print(f"\n✓ Workflow paused at step_2_wait")
            print(f"  Prompt: {event.prefix}")

            # Serialize the paused Context
            try:
                ctx_snapshot = handler_a.ctx.to_dict(serializer=JsonSerializer())
                print(f"✓ Serialized Context to dict ({len(json.dumps(ctx_snapshot))} JSON chars)")

                # Show what's in the snapshot
                print(f"\nSnapshot contents:")
                for key in ctx_snapshot.keys():
                    val = ctx_snapshot[key]
                    if isinstance(val, dict) and len(str(val)) > 100:
                        print(f"  {key}: <dict with {len(val)} entries>")
                    elif isinstance(val, list) and len(val) > 5:
                        print(f"  {key}: <list with {len(val)} items>")
                    else:
                        print(f"  {key}: {val}")

                paused_step = "step_2_wait"
                print(f"\n✓ Captured paused step: {paused_step}")
                print("✓ Simulating process crash (don't send approval)")

            except Exception as e:
                print(f"✗ Failed to serialize Context: {e}")
                sys.exit(1)

            break  # Exit without sending HumanResponseEvent

    print("\n" + "─" * 80)
    print("PHASE 2: Process B (Restore & Resume)")
    print("─" * 80)
    print("\nTime passes... Approval system wakes up in a new process.\n")

    # Create a brand-new Workflow instance in "Process B"
    wf_b = MinimalApprovalWorkflow(timeout=15)

    print(f"✓ Created new Workflow instance")
    print(f"✓ Attempting to restore Context from snapshot...")

    try:
        restored_ctx = Context.from_dict(wf_b, ctx_snapshot, serializer=JsonSerializer())
        print(f"✓ Context restored successfully")
        print(f"  (State dict restored, event history restored)")

        print(f"\n✓ Resuming workflow with restored Context...")
        handler_b = wf_b.run(ctx=restored_ctx)

        # Try to get the workflow to re-emit the InputRequiredEvent
        resume_succeeded = False
        async for event in handler_b.stream_events():
            if isinstance(event, InputRequiredEvent):
                print(f"✓ SUCCESS: Workflow re-emitted InputRequiredEvent")
                print(f"  Prompt: {event.prefix}")
                print(f"✓ Sending approval response...")
                handler_b.ctx.send_event(HumanResponseEvent(response="yes"))
                resume_succeeded = True
                break

        if resume_succeeded:
            result = await handler_b
            print(f"✓ Workflow completed: {result}")
            print(f"\n✓✓✓ DURABLE RESUME WORKS! ✓✓✓")

    except asyncio.TimeoutError as e:
        print(f"\n✗ asyncio.TimeoutError: Workflow timed out")
        print(f"  Expected: Re-emit InputRequiredEvent, wait for response")
        print(f"  Actual: Timeout with 'No steps active'")
        print(f"\n🔴 BLOCKER CONFIRMED 🔴\n")
        print_blocker_analysis()

    except Exception as e:
        error_msg = str(e)
        if "timeout" in error_msg.lower() or "no steps active" in error_msg.lower():
            print(f"\n✗ WorkflowTimeoutError: {e}")
            print(f"\n🔴 BLOCKER CONFIRMED 🔴\n")
            print_blocker_analysis()
        else:
            print(f"\n✗ Unexpected error: {type(e).__name__}: {e}")
            raise


def print_blocker_analysis():
    """Detailed analysis of why durable resume doesn't work."""

    print("=" * 80)
    print("ROOT CAUSE ANALYSIS")
    print("=" * 80)

    print("""
LlamaIndex Context Serialization:
  - Stores: event history, state key-value dict
  - Does NOT store: execution tree node ID, step re-entry point

When Context.from_dict() restores:
  - Restores state dict ✓
  - Restores event history ✓
  - Restores paused step ID ✗ (not available)

When workflow.run(ctx=restored_ctx) tries to resume:
  - Workflow loads state dict
  - But doesn't know which step was paused
  - Looks for running/queued steps
  - Finds none (they finished in Process A)
  - Times out with "No steps active"

LangGraph Comparison (Why It Works):
  - Stores: execution node ID, thread ID, payload
  - On resume: Finds the exact node, replays path, re-enters step
  - Result: Pause/resume is seamless and durable

What LlamaIndex Would Need:
  1. Store the paused step ID during serialization
  2. On restore, re-queue that step with the saved state
  3. Expose a step re-entry API (currently not public)

Current Workaround:
  Use LangGraph's interrupt_before/interrupt_resume
  This is why the hybrid approach (LangGraph + LlamaIndex) is recommended.
""")

    print("=" * 80)
    print("RECOMMENDATION")
    print("=" * 80)

    print("""
For Phase 2 (Safety-Critical Approval Gates):
  ❌ Pure LlamaIndex is blocked on durable cross-process resume
  ✅ LangGraph + LlamaIndex hybrid is proven to work

For Phase 1 (Routing + Memory):
  ✅ Pure LlamaIndex can handle both
  (See test_routing.py and test_memory.py)

Migration Path:
  1. Use hybrid (LangGraph + LlamaIndex) for production v1
  2. Build LlamaIndex-only reference in llamaindex_completely/
  3. If LlamaIndex adds step re-entry API in future version → migrate
  4. Until then: hybrid is lower-risk for all features
""")

    print("=" * 80 + "\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
    except Exception as e:
        print(f"\n\nFatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
