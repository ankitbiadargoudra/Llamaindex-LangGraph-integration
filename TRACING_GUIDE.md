# Tracing Guide — seeing where LangGraph stops and LlamaIndex starts

This is the practical answer to "how do I actually verify LangGraph is doing orchestration and LlamaIndex is doing the work, not just taking it on faith." Three ways, cheapest first: read the code boundary, read the logs you already have, then ask each framework's own introspection tools directly.

## 1. The boundary, in one sentence

**LangGraph never does RAG or writes SQL. LlamaIndex never knows what node runs next or which thread a conversation belongs to.** They meet at exactly one place: the three files in `app/services/graph/nodes/`.

| Layer | Owns | Never touches |
|---|---|---|
| LangGraph | Which node runs next, conversation state across turns, checkpointing | Chunking, embedding, retrieval, SQL generation |
| LlamaIndex | Retrieval pipeline steps, the NL-to-SQL agent's tool-calling loop | Which node comes next, thread/session state |

## 2. Where the boundary lives in the actual files

**Pure LangGraph — never imports `llama_index`:**
- [`app/services/graph/state.py`](./app/services/graph/state.py) — the state schema flowing through the graph
- [`app/services/graph/builder.py`](./app/services/graph/builder.py) — `StateGraph`, `add_node`, `add_conditional_edges`, `MemorySaver`
- [`app/services/graph/nodes/intent_classifier_node.py`](./app/services/graph/nodes/intent_classifier_node.py) — plain regex, zero LlamaIndex

**The boundary — LangGraph node functions that call into LlamaIndex:**
- [`rag_node.py:15-16`](./app/services/graph/nodes/rag_node.py#L15-L16) — `pipeline = build_default_rag_pipeline()` then `await pipeline.arun(query)`. Everything before that line is LangGraph handing off a plain string; everything inside `arun()` is LlamaIndex.
- [`sql_node.py:35-36`](./app/services/graph/nodes/sql_node.py#L35-L36) — `agent = NlpToSqlAgentDemo()` then `await agent.run(query, chat_history=chat_history)`. Note line 33: this is also where LangGraph's conversation state (`state["messages"]`) gets *translated* into a format LlamaIndex understands — that translation line is the clearest single piece of evidence of the two frameworks meeting, since it's literally converting one framework's message type into the other's.

**Pure LlamaIndex — never imports `langgraph`:**
- [`app/services/llamaindex/rag_engine.py`](./app/services/llamaindex/rag_engine.py) — `RetrievalPipeline`, its 5 steps, `VectorStoreIndex`
- [`app/services/llamaindex/sql_engine.py`](./app/services/llamaindex/sql_engine.py) — `FunctionAgent`, the SQL tools
- [`app/services/llamaindex/ingestion_engine.py`](./app/services/llamaindex/ingestion_engine.py) — `IngestionPipeline`

Quick sanity check you can run yourself: `grep -r langgraph app/services/llamaindex/` returns nothing, and `grep -r llama_index app/services/graph/builder.py app/services/graph/state.py` returns nothing. That's not a coincidence — it's the actual proof the layers are decoupled.

## 3. Reading the logs you already get from `python main.py`

Run any query and you'll see two visibly different *styles* of log line. This is not an accident — they come from two different logging systems:

```
2026-07-19 12:59:53,698 - INFO - Classified intent=sql for query='...'      <- OUR logger, in intent_classifier_node.py
2026-07-19 12:59:53,698 - INFO - sql_node handling query='...'               <- OUR logger, in sql_node.py (the boundary)
2026-07-19 12:59:53,701 - INFO - DATABASE_URL is set — connecting...         <- OUR logger, in sql_engine.py:get_database()
2026-07-19 12:59:53,796 - INFO - [tick] add: AgentWorkflowStartEvent(...)    <- LLAMA_INDEX's own instrumentation, NOT ours
2026-07-19 12:59:55,688 - INFO - [tick] add: ToolCall(tool_name='execute_sql_query'...)  <- LlamaIndex's FunctionAgent internals
2026-07-19 12:59:57,106 - INFO - [result] StopEvent(...)                     <- LlamaIndex's workflow engine finishing
```

The first three lines come from `logging.getLogger(__name__)` calls we wrote ourselves (search the codebase for `logger.info` — every one of those is ours). The `[tick]`, `[run_agent_step:0]`, `AgentWorkflowStartEvent`, `ToolCall`, `StopEvent` lines are **not** LangGraph and **not** our code — they're LlamaIndex's own internal workflow engine (the `workflows` package + `llama_index_instrumentation`) narrating its own tool-calling loop. LangGraph never sees any of that detail; as far as LangGraph is concerned, `sql_node` is a single async function it awaits and gets a dict back from.

For the RAG path, the equivalent split looks like:

```
2026-07-19 12:59:41,528 - INFO - Classified intent=rag for query='...'        <- ours (LangGraph node)
2026-07-19 12:59:41,529 - INFO - rag_node handling query='...'                 <- ours (the boundary)
2026-07-19 12:59:41,529 - INFO - RAG_DOCS_PATH set (./docs) — ingesting...     <- ours, in rag_engine.py
2026-07-19 12:59:48,695 - INFO - Registered pipeline step: [QueryReformulationStep]  <- ours, but describing LlamaIndex objects
2026-07-19 12:59:48,695 - INFO - [QueryReformulationStep] Reformulating query...      <- ours, logged from inside a LlamaIndex step class
```

(The RAG side is quieter because `rag_engine.py`'s steps use our own logger rather than LlamaIndex's instrumentation — but the *code* they're logging from, e.g. `QueryReformulationStep.execute()`, is 100% LlamaIndex.)

## 4. Proving it directly, not just by reading logs

These use each framework's own introspection API — nothing we built, nothing that could be faked by our own log messages.

### 4a. LangGraph: the graph is a real graph, not an if/else in disguise

```python
from app.services.graph.builder import build_graph

graph = build_graph()
print(graph.get_graph().draw_mermaid())
```

Output (verified — this is real, not illustrative):
```
graph TD;
	__start__ --> intent_classifier_node;
	intent_classifier_node -.-> rag_node;
	intent_classifier_node -.-> sql_node;
	rag_node --> __end__;
	sql_node --> __end__;
```
Paste that into a Mermaid renderer, or just read it: `intent_classifier_node` has two dotted (conditional) edges out. That's LangGraph's actual routing structure, introspected from the compiled graph object — not something we wrote as a comment.

### 4b. LangGraph: the checkpoint trail, independent of what LlamaIndex returned

```python
import asyncio
from app.services.graph.builder import build_graph
from app.services.llm.llm_factory import configure_llama_index

async def main():
    configure_llama_index()
    graph = build_graph()
    config = {"configurable": {"thread_id": "trace-demo"}}
    await graph.ainvoke(
        {"user_query": "how many devices are offline right now?",
         "messages": [{"role": "user", "content": "how many devices are offline right now?"}]},
        config=config,
    )
    for snap in reversed(list(graph.get_state_history(config))):
        print(f"next={snap.next}  intent={snap.values.get('intent')}  response_set={bool(snap.values.get('response'))}")

asyncio.run(main())
```

Verified output:
```
next=('__start__',)               intent=None   response_set=False
next=('intent_classifier_node',)  intent=None   response_set=False
next=('sql_node',)                intent=sql    response_set=False
next=()                           intent=sql    response_set=True
```
Four checkpoints, one per graph step — `intent` only appears after the classifier node runs, `response_set` only flips to `True` after `sql_node` runs. This is `MemorySaver`'s actual persisted state, read back out — it has no idea what `FunctionAgent` or SQL even are, it's just tracking *which node ran and what it wrote to state*.

### 4c. LlamaIndex: run the RAG/SQL pieces with zero LangGraph in the process at all

Every function LangGraph's nodes call is also directly importable and runnable on its own — proof the LlamaIndex logic doesn't secretly depend on being inside a graph:

```python
import asyncio
from app.services.llamaindex.rag_engine import build_default_rag_pipeline
from app.services.llm.llm_factory import configure_llama_index

configure_llama_index()
pipeline = build_default_rag_pipeline()
context = asyncio.run(pipeline.arun("How do I factory reset a Neat Bar?"))
print(context.final_response)
```
No `import langgraph` anywhere in that snippet, and it produces the same answer you'd get through the full app. `scripts/check_llm_connections.py` and `scripts/run_ingestion.py` are further examples already in the repo of calling into the LlamaIndex layer directly, bypassing LangGraph entirely.

## 5. Where LlamaIndex's responses actually get persisted

Short answer: **LlamaIndex has no persistence of its own in this codebase. All persistence is LangGraph's `MemorySaver`, and it captures LlamaIndex's output because both nodes explicitly copy it into their return value** (`rag_node.py`'s `context.final_response`, `sql_node.py`'s `result["answer"]`) — that return value is exactly what `MemorySaver` checkpoints.

Run `python scripts/verify_persistence.py` for a live, end-to-end proof (verified output below is real, from an actual run, not illustrative):

1. **Both a RAG answer and a SQL answer land in the same persisted `messages` list**, in order, verbatim:
   ```
   [0] human    : 'How do I factory reset a Neat Bar?'
   [1] ai       : '**To factory reset a Neat Bar, follow these steps:**...'
   [2] human    : 'How many devices are offline right now?'
   [3] ai       : 'There is currently **1** device offline across the fleet...'
   ```
2. **A different `thread_id` sees none of it** (`{}`) — proving this is per-conversation persistence, not a global cache.
3. **A fresh `RetrievalPipeline`/`NlpToSqlAgentDemo` object has no memory attribute at all** — `vars()` on them shows only `_steps` or `db`/`collector`/`tools_handler`. Nothing conversational. If you called either directly, bypassing LangGraph, it would have zero idea any prior turn existed.
4. **The honest limit**: calling `build_graph()` a second time — which is what restarting `python main.py` does — gets a brand-new, empty `MemorySaver()` for the *same* `thread_id`. Persistence survives only as long as one compiled graph object stays alive in one process. This is the deliberate POC scope noted in `SETUP.md` — production would swap `MemorySaver()` for `AsyncPostgresSaver` in `builder.py` for real cross-restart persistence.

## 6. If you want a real graphical trace UI (optional, not required)

LangSmith (LangChain/LangGraph's tracing product) is already installed as a dependency of `langgraph` — you don't need a new package, just environment variables:

```
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your key from smith.langchain.com>
```

Set those in `.env`, restart `main.py`, and every run gets a clickable trace at smith.langchain.com showing each LangGraph node as a span, with the LlamaIndex calls nested inside it — the same boundary described above, but as a UI instead of log-reading. This needs a (free-tier) LangSmith account, so it's optional — everything in sections 1-4 above requires nothing beyond what's already in this repo.
