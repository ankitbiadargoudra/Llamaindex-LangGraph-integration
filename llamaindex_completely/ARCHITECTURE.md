# Pure LlamaIndex Architecture — Design Decisions & Tradeoffs

## Overview

This is a complete reimplementation of F8 Conversational AI using **only** LlamaIndex Workflow, Context, and Memory — no LangGraph.

**Goal**: Prove what LlamaIndex can and cannot do, and identify blockers for a potential future migration.

---

## Layer 1: Orchestration (ConversationalAIWorkflow)

### Design: Event-Based Routing via Type Union Returns

**How It Works**:
```python
class ConversationalAIWorkflow(Workflow):
    @step
    def classify(self, ev: StartEvent) -> Union[RagBranch, SqlBranch, OtherBranch]:
        if "sql keywords" in query: return SqlBranch(query=query)
        elif "rag keywords" in query: return RagBranch(query=query)
        else: return OtherBranch(query=query)

    @step
    async def handle_rag(self, ev: RagBranch) -> StopEvent: ...
    @step
    async def handle_sql(self, ev: SqlBranch) -> StopEvent: ...
    @step
    async def handle_other(self, ev: OtherBranch) -> StopEvent: ...
```

**Why This Works**:
- LlamaIndex Workflow has built-in event routing based on return type annotations
- Each step method is automatically queued when its event type is emitted
- Same engine powers `FunctionAgent` internally (not a new feature)
- No need to explicitly define edges or routing logic

**Tradeoff vs LangGraph**:
| Aspect | LangGraph | LlamaIndex |
|--------|-----------|-----------|
| Routing | Explicit `conditional_edge()` mapping | Implicit via type union |
| Weighted probability | ✅ Supported | ❌ Not supported |
| Loop back edges | ✅ Native | ❌ Requires custom event cycles |
| Visibility | Explicit graph visualization | Implicit in step definitions |

**Verdict**: ✅ **Functionally equivalent for sequential routing**. Type union is cleaner syntax, but less flexible for probabilistic branching or complex DAGs.

---

## Layer 2: Memory (DualLayerMemory)

### Design: Separate Chat History from Workflow State

**Architecture**:
```python
class DualLayerMemory:
    ├── Layer 1: Chat History
    │   ├── ChatMemoryBuffer (message buffer)
    │   ├── SimpleChatStore (persistent storage)
    │   └── Serialization: JSON file (portable)
    │
    └── Layer 2: Workflow State
        ├── Context snapshots (workflow state dict)
        ├── Serialization: JSON file (portable)
        └── Usage: Advanced scenarios (NOT durable cross-process resume)
```

### Why Dual Layer?

**Problem**: LlamaIndex doesn't have a single "checkpointer" like LangGraph's `MemorySaver`.
- `Memory` class manages chat history only (not workflow control flow)
- `Context` manages workflow state but isn't auto-managed across runs
- Need both for complete state coverage

**Solution**: Wrap both layers and provide unified interface.

```python
memory = DualLayerMemory(session_id="user-123")

# Chat history (multi-turn messages)
await memory.add_message("user", "Turn 1: hello")
await memory.add_message("assistant", "Turn 1: hi")
await memory.add_message("user", "Turn 2: what did I say?")
history = await memory.get_chat_history()  # sees all 3 messages

# Workflow state (snapshots for advanced scenarios)
snapshot_key = await memory.save_context_snapshot(ctx, step_name="classify")
# Later: retrieved = memory.get_context_snapshot(snapshot_key)

# Persistence (both layers → JSON)
await memory.persist_to_file("memory.json")
restored = await DualLayerMemory.load_from_file("memory.json")
```

**Tradeoff vs LangGraph MemorySaver**:
| Aspect | LangGraph MemorySaver | DualLayerMemory |
|--------|-----|-----|
| Chat history | Stored in state dict | Separate ChatMemoryBuffer |
| Workflow state | Automatic per-node checkpoint | Manual snapshot API |
| Thread_id | Built-in, transparent | Must pass session_id explicitly |
| Recovery | Automatic on next run | Manual get_context_snapshot() |
| Durability | Proven cross-process | Chat works; state resume broken |

**Verdict**: ⚠️ **Functional for basic multi-turn, but less automatic than LangGraph's threading model**.

---

## Layer 3: Human-in-the-Loop (Confirmation Gate)

### Design: InputRequiredEvent + wait_for_event()

**How It Works** (same-process):
```python
@step
async def propose_action(self, ctx: Context, ev: StartEvent) -> InputRequiredEvent:
    return InputRequiredEvent(prefix="Confirm action?")

@step
async def await_confirmation(self, ctx: Context, ev: InputRequiredEvent) -> StopEvent:
    response = await ctx.wait_for_event(HumanResponseEvent)
    return StopEvent(result="EXECUTED" if response.response.lower() == "yes" else "CANCELLED")

# In caller:
handler = workflow.run(action="reboot device")
async for event in handler.stream_events():
    if isinstance(event, InputRequiredEvent):
        response = input(event.prefix)  # Blocks, waits for human
        handler.ctx.send_event(HumanResponseEvent(response=response))
```

**Behavior** (same-process):
- ✅ Pauses at `wait_for_event()`
- ✅ Emits `InputRequiredEvent` to caller
- ✅ Caller reads human input
- ✅ Caller sends `HumanResponseEvent` via `ctx.send_event()`
- ✅ `await_confirmation` step receives it and branches correctly

**Behavior** (cross-process / durable resume):
- ❌ Pausing works: `ctx.to_dict(serializer=JsonSerializer())` produces valid JSON
- ❌ Restoring fails: `Context.from_dict()` doesn't re-hydrate paused step
- ❌ Result: `WorkflowTimeoutError("No steps active")` after timeout

**Tradeoff vs LangGraph interrupt_before**:
| Aspect | LangGraph interrupt_before | LlamaIndex wait_for_event |
|--------|--------|--------|
| Same-process pause | ✅ Works | ✅ Works |
| Cross-process pause | ✅ Works (durable) | ❌ Broken (no resume) |
| Serialization | ✅ Proven | ⚠️ Works but can't resume |
| Re-entry | ✅ Via interrupt_resume | ❌ No re-entry API |

**Verdict**: ❌ **Blocked for Phase 2 safety features**. Same-process works, but safety-critical approvals that happen offline are not supported.

---

## Why Cross-Process Resume Is Blocked

### The Missing Piece: Execution Tree

**LangGraph's Approach**:
```
Store: {
  thread_id: "cli-session",
  node_id: "action_node",
  checkpoint_payload: {...state},
  before_interrupt: True
}

On resume:
  1. Fetch checkpoint by thread_id + node_id
  2. Replay control flow up to action_node
  3. Re-enter action_node with saved payload
  4. Resume from await interrupt_resume()
```

**LlamaIndex's Approach**:
```
Store: {
  event_history: [StartEvent, RagBranch, ...],
  state_dict: {...},
  running_steps: [],
  queued_steps: []
}

On restore:
  1. Restore state_dict ✓
  2. Restore event_history ✓
  3. But: no node_id, no re-entry point
  4. Workflow loads state, looks for active steps
  5. Finds none (all finished in Process A)
  6. Timeout: "No steps active"
```

**What Would Be Needed**:
1. Store the paused step ID during `Context.to_dict()`
2. Store which line within that step (e.g., "waiting at ctx.wait_for_event(HumanResponseEvent)")
3. Expose a step re-entry API: `workflow.run_from_step(step_id, ctx, event)`
4. Currently: None of these are available in llama-index-core 0.14.x

---

## System Boundaries & Choices

### Why Not Use Memory.from_defaults()?

`Memory.from_defaults(session_id=..., async_database_uri=...) `provides PostgreSQL backing.

**Attempted**:
```python
memory = Memory.from_defaults(
    session_id="user-123",
    async_database_uri="postgresql+asyncpg://localhost:5432/db"
)
```

**Result**: 💥 `greenlet library is required... DLL load failed` on Windows.

**Root Cause**: `asyncpg` requires greenlet for async context switching; greenlet compilation fails in some Windows environments.

**Workaround**: 
- Use in-memory SQLite (default) → portable, but loses durability
- Or run on Linux/Mac where greenlet compiles successfully

**Decision**: DualLayerMemory uses `SimpleChatStore` (JSON-based) for maximum portability.

---

### Why Not Use FunctionAgent.run(memory=...)?

`FunctionAgent` accepts a `memory=` parameter, but it's not wired up reliably.

**Tested** (test_llamaindex_native_memory2.py):
```python
memory = ChatMemoryBuffer.from_defaults(chat_store=SimpleChatStore(), ...)

# Turn 1
r1 = await agent.run("My name is Alice", memory=memory)

# Turn 2 (same memory object)
r2 = await agent.run("What's my name?", memory=memory)
# Expected: Agent knows "Alice"
# Actual: Agent has no knowledge of Turn 1
```

**Root Cause**: `FunctionAgent.run()` doesn't auto-inject the `memory=` parameter into the agent's internal chat history handling.

**Workaround** (already in use, sql_node.py):
```python
# Manual history management
history = [ChatMessage(role="user", content="..."), ...]
response = await agent.run(query, chat_history=history)
```

**Verdict**: The "automatic" memory wiring doesn't work; manual state passing is required anyway.

---

## Comparison: Orchestration Models

### LangGraph (Current, Proven)

```
StateGraph
├── Nodes (3): intent_classifier, rag_node, sql_node
├── Edges:
│   ├── intent_classifier → rag_node (if intent=="rag")
│   ├── intent_classifier → sql_node (if intent=="sql")
│   └── both → END
├── Checkpointer: MemorySaver (in-memory, keyed by thread_id)
├── State management: Automatic, state dict passed between nodes
└── Session threading: thread_id (fixed per CLI session)

On each user turn:
  1. graph.astream({"messages": [...]}, config={"configurable": {"thread_id": "cli-session"}})
  2. LangGraph automatically passes state through nodes
  3. MemorySaver creates checkpoint after each node
  4. Next turn: fetches checkpoint, appends new message, continues

On Phase 2 approval:
  1. interrupt_before pauses at action_node
  2. MemorySaver saves state at pause point
  3. Human approves (hours later, new process)
  4. interrupt_resume with thread_id resumes from pause
```

**Pros**:
- ✅ All 3 responsibilities (routing, memory, approval gates) proven working
- ✅ Transparent threading via thread_id
- ✅ Automatic checkpoint per node
- ✅ Durable pause/resume via interrupt_before/interrupt_resume
- ✅ Well-documented, wide adoption

**Cons**:
- Requires LangGraph import (additional framework)
- State passing is implicit (harder to debug if something goes wrong)

---

### LlamaIndex (Reference Implementation)

```
Workflow (ConversationalAIWorkflow)
├── Steps (4): classify, handle_rag, handle_sql, handle_other
├── Routing: Union[RagBranch, SqlBranch, OtherBranch] return types
├── Memory: DualLayerMemory (ChatMemoryBuffer + Context snapshots)
└── Session threading: Manual via Context passed to each run()

On each user turn:
  1. memory = DualLayerMemory(session_id="user-123")  # Create or restore
  2. ctx = Context(workflow)  # Create or restore
  3. await workflow.run(query, ctx=ctx, memory=memory)
  4. Extract response from StopEvent
  5. On next turn: pass same ctx and memory

On Phase 2 approval (same process):
  1. InputRequiredEvent pauses at wait_for_event()
  2. Caller sends HumanResponseEvent via ctx.send_event()
  3. Step resumes and branches

On Phase 2 approval (cross-process): ❌ BLOCKED
  1. ctx.to_dict() produces JSON snapshot
  2. Process dies, new process restores ctx
  3. Context.from_dict() restores state but not paused step
  4. Workflow.run() finds no active steps, times out
```

**Pros**:
- ✅ Single framework (no LangGraph needed)
- ✅ Routing works cleanly via type union
- ✅ Memory works for basic multi-turn
- ✅ Same-process approval gates work

**Cons**:
- ❌ No durable cross-process pause/resume (Phase 2 blocker)
- ⚠️ Manual context/memory passing (less automatic than thread_id)
- ⚠️ FunctionAgent memory integration unreliable
- ❌ Async Postgres backing fails on Windows

---

## Recommendation for Production

### Phase 1 (Routing + Multi-Turn Memory)

**Can Use**: Pure LlamaIndex (`llamaindex_completely/`)
- Routing via `Union[Event]` return types ✅
- Multi-turn memory via `ChatMemoryBuffer` ✅
- No Phase 2 approval gates needed yet

**Advantage**: Single framework, smaller mental model

**Risk**: Medium (less proven than LangGraph for production)

---

### Phase 2 (Safety-Critical Approval Gates)

**Must Use**: LangGraph + LlamaIndex hybrid (current architecture)
- Durable pause/resume via `interrupt_before` / `interrupt_resume` ✅
- Automatic state threading via `thread_id` ✅
- All 3 responsibilities proven end-to-end ✅

**Advantage**: Proven, low-risk, well-documented

**Risk**: Low (we've already tested everything)

---

### Migration Path (If LlamaIndex Improves)

If LlamaIndex adds a step re-entry API in a future version (e.g., v0.15+):

1. `workflow.run_from_step(step_id, ctx, event)` ← new capability
2. `Context.to_dict()` stores step_id ← new capability
3. Cross-process resume becomes possible

Then:
- Build pure LlamaIndex version in production
- Keep LangGraph for backward compatibility (optional)
- Leverage single-framework benefits

**Timeline**: Uncertain (depends on LlamaIndex roadmap)

---

## Files & Testing

### Proof-of-Concept Code
- `app/workflow/orchestrator.py` — main Workflow class
- `app/workflow/events.py` — event types
- `app/workflow/memory_layer.py` — dual-layer memory wrapper

### Test Suite
- `tests/test_routing.py` — ✅ 3-path branching works
- `tests/test_memory.py` — ✅ Multi-turn chat history works
- `tests/test_confirmation_gate.py` — ⚠️ Same-process works, cross-process blocked
- `tests/test_durable_resume.py` — ❌ Documents the blocker in detail

### Running Tests
```bash
pytest tests/ -v --tb=short
```

Each test prints findings, tradeoffs, and recommendations.

---

## Final Checklist

| Responsibility | LlamaIndex | LangGraph | Recommended |
|---|---|---|---|
| Query routing (3 paths) | ✅ Production-ready | ✅ Proven | Either (LlamaIndex simpler syntax) |
| Multi-turn memory | ✅ Works | ✅ Proven | Either (LangGraph more automatic) |
| **Phase 2: Approval gates** | ❌ **Blocked** | ✅ **Proven** | **LangGraph (required)** |
| Overall safety/durability | ⚠️ Partial | ✅ Proven | **Hybrid (stay current)** |

---

**Conclusion**: Stay with LangGraph + LlamaIndex hybrid for production F8 and F5. Use this `llamaindex_completely/` folder as a reference for future LlamaIndex-only patterns if the framework improves.
