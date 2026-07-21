# Pure LlamaIndex Orchestration — F8 Conversational AI Reference Implementation

This folder demonstrates a complete LlamaIndex-only alternative to the current LangGraph + LlamaIndex hybrid architecture. It is a **proof-of-concept and reference** showing what LlamaIndex can and cannot do for orchestration responsibilities.

## What This Proves

✅ **Can Do** (Production-ready):
- Route a query to one of 3 paths (RAG / SQL / Other) via event-based branching
- Maintain multi-turn conversation memory (ChatMemoryBuffer + SimpleChatStore)
- Handle human-in-the-loop confirmation gates (same-process)

⚠️ **Caveat**:
- Durable cross-process pause/resume for approval gates is **blocked** (Context.from_dict() doesn't re-hydrate paused steps)

❌ **Cannot Do**:
- Phase 2 action confirmation that survives across process boundaries (this is the critical blocker for safety-critical features)

## Quick Start

```bash
# From the project root:
cd llamaindex_completely

# Run routing verification
python -m pytest tests/test_routing.py -v

# Run memory verification
python -m pytest tests/test_memory.py -v

# Run confirmation gate (same-process)
python -m pytest tests/test_confirmation_gate.py -v

# Run end-to-end workflow
python -m pytest tests/test_end_to_end.py -v

# See the blocker (durable resume fails)
python -m pytest tests/test_durable_resume.py -v
```

## Architecture

```
Orchestrator (Pure Workflow)
  ├── Step 1: classify() → union[RagBranch, SqlBranch, OtherBranch]
  │   └── Keyword heuristic routing (same as current LangGraph intent classifier)
  ├── Step 2a: handle_rag() → pulls from RetrievalPipeline (same as rag_node.py)
  ├── Step 2b: handle_sql() → pulls from FunctionAgent (same as sql_node.py)
  └── Step 2c: handle_other() → fallback response

Memory Layer (Dual)
  ├── ChatMemoryBuffer + SimpleChatStore → chat history across turns
  ├── Context snapshots → full workflow state (for advanced scenarios)
  └── Both are JSON-serializable

CLI (Terminal)
  ├── Input loop reads user query
  ├── Drives: await workflow.run(query, ctx=ctx, memory=memory)
  └── Maintains ctx and memory across turns (thread equivalent: thread_id)
```

## Known Limitations

### 1. Durable Pause/Resume is Broken

This is the **critical blocker** for Phase 2 safety requirements.

**What works**:
- Pause in same process, human approves in same process, resume in same process → ✅

**What doesn't work**:
- Pause, serialize Context, restore Context in new process, resume → ❌ TimeoutError
- Root cause: `Context.from_dict()` doesn't know how to re-enter a paused step's execution

**Why LangGraph works**:
- LangGraph stores the execution tree node + payload; on resume, it replays that exact path
- LlamaIndex stores event history + state dict, but not the control-flow tree

**Workaround for Phase 2**:
- If approval must happen in same process → use this implementation
- If approval must happen in a different process/service → stay with LangGraph hybrid

### 2. FunctionAgent Memory Integration is Unreliable

`FunctionAgent.run(memory=memory)` doesn't auto-inject memory into agent's chat history.

**Workaround**: Pass `chat_history=` explicitly (same pattern already in `sql_node.py`).

### 3. Async SQL Memory Fails on Windows

`Memory.from_defaults(async_database_uri="postgresql+asyncpg://...")` crashes with greenlet DLL error.

**Workaround**: Use in-memory SQLite (default, loses durability) or run on Linux.

## File Structure

```
llamaindex_completely/
├── README.md                           (this file)
├── ARCHITECTURE.md                     (detailed design decisions)
├── main.py                             (CLI entrypoint)
├── app/
│   ├── workflow/
│   │   ├── orchestrator.py             (main Workflow class)
│   │   ├── events.py                   (event definitions)
│   │   └── memory_layer.py             (memory wrapper)
│   ├── services/
│   │   ├── llamaindex/
│   │   │   ├── rag_engine.py           (RetrievalPipeline, 5-step RAG)
│   │   │   ├── sql_engine.py           (NlpToSqlAgentDemo, FunctionAgent)
│   │   │   └── ingestion_engine.py     (document ingestion)
│   │   └── llm/
│   │       └── llm_factory.py          (Gemini/Groq/Mock LLM factory)
│   └── terminal/
│       └── cli.py                      (input loop, drives workflow)
├── tests/
│   ├── test_routing.py                 (3-path branching)
│   ├── test_memory.py                  (multi-turn chat history)
│   ├── test_confirmation_gate.py       (human-in-the-loop, same-process)
│   ├── test_durable_resume.py          (documents the blocker)
│   └── test_end_to_end.py              (full workflow integration)
└── docs/
    └── COMPARISON.md                   (LangGraph vs LlamaIndex table)
```

## Why This Matters

This POC answers the strategic question: **"Can we migrate entirely to LlamaIndex and drop LangGraph?"**

**Answer**: Not yet, unless Phase 2 is deferred.

- **Phase 1 features** (routing + memory) → LlamaIndex handles cleanly
- **Phase 2 features** (safety-critical approvals) → LangGraph remains best-fit until LlamaIndex adds step re-entry API

## When to Use Each Approach

### Use LlamaIndex-Only (`llamaindex_completely/`) If:
- Phase 2 approval gates are NOT required
- You want a single framework in the stack
- You don't need cross-process durable pause/resume
- You're OK with manual memory management (passing memory= to each run)

### Use LangGraph + LlamaIndex Hybrid (main `/app`) If:
- Phase 2 approval gates ARE required (safety-critical features)
- You need proven durable checkpoint/resume
- You want "automatic" state threading via thread_id
- You need well-established patterns and wide community adoption

## Testing

Run the test suite to see all findings in action:

```bash
pytest tests/ -v --tb=short
```

Each test file has docstrings explaining what it proves and why.

## Further Reading

- `LLAMAINDEX_ONLY_APPROACH.md` (project root) — full analysis with evidence
- `ARCHITECTURE.md` (this folder) — design decisions
- `docs/COMPARISON.md` — LangGraph vs LlamaIndex detailed table

