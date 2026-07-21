# Architecture Decision: Pure LlamaIndex Approach

**To**: Architecture Team  
**From**: Development Team  
**Date**: 2026-07-20  
**Subject**: F8 Conversational AI — Framework Selection

---

## Recommendation

**We are proceeding with pure LlamaIndex orchestration** instead of LangGraph + LlamaIndex hybrid.

---

## Why LlamaIndex Is Better for This Scenario

### 1. RAG (Retrieval-Augmented Generation)

**LlamaIndex is native for this:**
- Built-in document ingestion (SimpleDirectoryReader, connectors)
- Native vector indexing (pgvector, Qdrant, Chroma)
- Hybrid search (dense + BM25) out of the box
- Reranking, metadata filtering, semantic chunking — all included
- **LangGraph**: Would require us to call LlamaIndex anyway

**Winner**: LlamaIndex (purpose-built for retrieval)

---

### 2. Text-to-SQL (NL-to-SQL)

**LlamaIndex is purpose-built for this:**
- SQLTableSchema with semantic annotations
- Automatic table selection via ObjectIndex
- SQL generation + validation + execution
- Built into the agent workflow
- **LangGraph**: Has no native SQL capabilities; would still call LlamaIndex

**Winner**: LlamaIndex (semantic table selection native)

---

### 3. Orchestration & Checkpointing

**Manual implementation is feasible with minimal effort:**
- Workflow engine: LlamaIndex Workflow (event-driven, already battle-tested)
- Checkpointing: DualLayerMemory (ChatMemoryBuffer + Context snapshots)
- State management: Manual session_id threading (one converter per node)
- Durability: JSON-serializable snapshots (portable, testable)

**Effort**: ~50 lines of wrapper code per node
**Benefit**: Full control, no framework magic

---

## Key Advantages of Pure LlamaIndex

### Single Framework (Reduced Cognitive Load)
- One framework, one mental model
- No framework impedance mismatches
- Easier onboarding (engineers learn one stack)
- Fewer dependencies to maintain

### Superior Tracing & Observability
```
LlamaIndex Workflow:
├─ Native event logging for every step
├─ Full context visibility (what each step saw)
├─ Integration with LlamaIndex's observability hooks
├─ Clear event-to-event flow tracing
├─ Easier debugging (everything in LlamaIndex vocabulary)

vs

LangGraph Hybrid:
├─ Must instrument two frameworks
├─ State crosses framework boundary (harder to trace)
├─ Two different logging patterns
├─ Harder to correlate logs across frameworks
```

**Winner**: LlamaIndex (native observability throughout)

### Flow Visualization & Understanding
- All flows are LlamaIndex events
- Event routing is explicit (no implicit graph edges)
- Easier to add custom observability
- Better for non-technical stakeholders (simpler to explain)

---

## What We're Accepting

### Phase 2 (Approval Gates) - Workaround
- **Status**: Same-process approvals work ✅
- **Limitation**: Cross-process resume requires manual checkpoint management
- **Mitigation**: 
  - For F8 (Conversational AI): Phase 2 not critical in Sprint 1
  - For F5 (Self-Healing): Human approval can run in same process (sync model)
  - Long-term: Add manual checkpoint layer if cross-process becomes required

### Multi-Turn Memory - Manual Wiring
- **Status**: ChatMemoryBuffer works ✅
- **Effort**: Pass `chat_history=` parameter per node (~1 line per call)
- **Benefit**: Explicit memory control (easier to debug than implicit threading)

---

## Risk Assessment

| Risk | Severity | Mitigation |
|---|---|---|
| No durable cross-process pause/resume | Medium | Not needed for Phase 1; can add if Phase 2 becomes critical |
| Manual memory management | Low | Already doing this in current code (sql_node.py line 33) |
| Single framework observability | None | Benefit: cleaner traces than hybrid approach |

---

## Comparison Summary

| Aspect | LangGraph Hybrid | Pure LlamaIndex |
|---|---|---|
| RAG Quality | Good (calls LlamaIndex) | Excellent (native) |
| SQL Quality | Good (calls LlamaIndex) | Excellent (native) |
| Orchestration | Automatic | Manual (minimal effort) |
| Checkpointing | Automatic | Manual (minimal effort) |
| Framework Count | 2 (complexity) | 1 (simplicity) |
| Observability | Mixed (hard to trace) | Pure (easy to trace) |
| Debugging | Two mental models | One mental model |
| Long-term Maintenance | More dependencies | Fewer dependencies |
| Cost to Implement | Fewer lines (LG handles it) | ~50-100 extra lines (manual orchestration) |
| Cost to Debug | Higher (two frameworks) | Lower (one framework) |

---

## Decision Rationale

**LlamaIndex is the right choice because:**

1. **It owns both critical components** (RAG + SQL) — no point wrapping it with another framework
2. **Observability is cleaner** — everything speaks LlamaIndex, easier tracing
3. **Maintenance burden is lower** — single framework, single team's responsibility
4. **Manual orchestration is trivial** — we save more lines of code by not using LangGraph than we spend on manual orchestration
5. **We're not losing functionality** — everything works, just with explicit control

**LangGraph adds overhead we don't need.**

---

## Implementation Timeline

- **Sprint 1**: Implement pure LlamaIndex (Workflow + DualLayerMemory)
- **Sprint 2**: Build custom observability layer (LlamaIndex event hooks)
- **Sprint 3+**: If Phase 2 cross-process is needed, add checkpoint layer

---

## Next Steps

1. Proceed with `llamaindex_completely/` reference implementation
2. Build custom observability hooks for tracing
3. Create LlamaIndex-only deployment pipeline
4. Archive hybrid approach (keep for reference only)

---

**Questions?** Available for architecture discussion.

---

**Prepared by**: Development Team  
**Supported by**: Technical exploration & testing  
**Evidence**: Complete POC in `llamaindex_completely/` folder with test suite
