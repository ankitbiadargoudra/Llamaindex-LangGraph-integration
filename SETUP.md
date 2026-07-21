# F8 Conversational AI POC — LangGraph + LlamaIndex Scaffold

## Context

This POC proves out the architecture recommended in `LlamaIndex_LangGraph_Exploration.docx` (AV Device Intelligence Platform, F8 Conversational AI, Micron / In Time Tec, Sprint 1): **LangGraph owns orchestration and state, LlamaIndex owns retrieval/query components, plain Python owns anything that's just business logic.** LangGraph never touches the vector store or database directly — it calls LlamaIndex pipeline/agent code from inside node functions.

Three real (not stub) LlamaIndex blueprint scripts were supplied and are wired into the graph as the RAG and NL-to-SQL nodes' actual logic:

- **`retrieval_pipeline_demo.py`** — step-based RAG pipeline (`QueryReformulationStep` → `HybridRetrievalStep` → `CohereRerankingStep` → `TableCatalogStep` → `ResponseSynthesisStep`), orchestrated by `RetrievalPipeline.arun()`. Falls back to built-in mock retrieval nodes when no `vector_index` is supplied.
- **`nlp_to_sql_demo.py`** — `NlpToSqlAgentDemo`, a `FunctionCallingAgentWorker`-based NL-to-SQL agent with a detailed system prompt (summary-row handling, text normalization, ranking rules) and an in-memory `MockDatabase` (SQLite) standing in for Postgres.
- **`ingestion_pipeline_demo.py`** — `IngestionPipelineDemo`, chunking + embedding + vector store write (Qdrant in-memory by default), plus metadata-budget pruning.

All three originally called their own local `init_models()` (OpenAI/Azure/Mock only). This is consolidated into one shared `llm_factory` service.

Decisions locked in:
- **LLM provider**: Gemini (key present in project `.env` as `GEMINI_API_KEY`), Groq as a second option, Mock as offline fallback. OpenAI/Azure paths from the demo files are dropped.
- **SQL database**: read `DATABASE_URL` from env — if set, connect to a real DB; if unset, fall back to the existing `MockDatabase` SQLite demo data. Table registry/schema metadata for a real DB is **not** built yet (unknown schema) — left as a clearly marked TODO.
- **RAG ingestion**: stays a fully separate, manually-run script for now. It is **not** wired into the live graph. `rag_node` keeps using `retrieval_pipeline_demo.py`'s built-in mock retrieval fallback until a real `vector_index` is wired in later.
- **Topology**: 2-way split — `intent_classifier_node` → `rag_node` OR `sql_node`.
- **Conversation state**: LangGraph `MemorySaver` (in-memory checkpointer).
- **Tooling**: `venv` + `requirements.txt`.

## Directory Structure

```
project_root/
├── requirements.txt
├── .env                                    # GEMINI_API_KEY set; DATABASE_URL/GROQ_API_KEY/RAG_DOCS_PATH as commented-out placeholders
├── .env.example
├── main.py                                 # entrypoint: python main.py
├── SETUP.md                                # this file
├── LlamaIndex_LangGraph_Exploration.docx   # source design doc
├── scripts/
│   └── run_ingestion.py                    # standalone manual ingestion runner — NOT called by the graph
└── app/
    ├── __init__.py
    ├── config/
    │   ├── __init__.py
    │   └── settings.py                     # Settings: GEMINI_API_KEY, GROQ_API_KEY, DATABASE_URL, RAG_DOCS_PATH, model names — read via python-dotenv
    ├── services/
    │   ├── __init__.py
    │   ├── llm/
    │   │   ├── __init__.py
    │   │   └── llm_factory.py              # get_llm() / get_embed_model() — Gemini first, Groq second, Mock fallback
    │   ├── llamaindex/
    │   │   ├── __init__.py
    │   │   ├── ingestion_engine.py         # IngestionPipelineDemo, calls llm_factory
    │   │   ├── rag_engine.py               # RetrievalContext + all 5 steps + RetrievalPipeline, calls llm_factory
    │   │   └── sql_engine.py               # NlpToSqlAgentDemo + MockDatabase + get_database(), calls llm_factory
    │   └── graph/
    │       ├── __init__.py
    │       ├── state.py                    # ConversationState TypedDict (messages, user_query, intent, response)
    │       ├── builder.py                  # build_graph(): StateGraph, 3 nodes, conditional edge, compile(checkpointer=MemorySaver())
    │       └── nodes/
    │           ├── __init__.py
    │           ├── intent_classifier_node.py   # keyword heuristic (sql keywords vs default-to-rag), sets state["intent"]
    │           ├── rag_node.py                  # async — builds RetrievalPipeline from rag_engine.py, awaits .arun(query), writes state["response"]
    │           └── sql_node.py                  # sync — builds NlpToSqlAgentDemo from sql_engine.py, calls .run(query), writes state["response"]
    └── terminal/
        ├── __init__.py
        └── cli.py                          # async input loop (asyncio), graph.astream(...), prints per-node output, fixed thread_id for multi-turn memory
```

## Key Implementation Details

- **`llm_factory.py`**: `get_llm()` checks `GEMINI_API_KEY` → returns `llama_index.llms.gemini.Gemini(...)`; else `GROQ_API_KEY` → `llama_index.llms.groq.Groq(...)`; else `MockLLM`. `get_embed_model()` checks `GEMINI_API_KEY` → `llama_index.embeddings.gemini.GeminiEmbedding(...)`; else `MockEmbedding` (Groq has no embedding endpoint — TODO if Groq-only is ever used for a real run). Also sets `llama_index.core.Settings.llm` / `.embed_model` globally.
- **`sql_engine.py` — `get_database()`**: if `settings.DATABASE_URL` is set, builds a small wrapper around SQLAlchemy (`create_engine` + `text()`, rows as dicts via `.mappings()`) exposing the same `execute_select(sql) -> List[Dict]` interface `MockDatabase` already has. If unset, uses `MockDatabase` unchanged. `SqlAgentTools.registry` (table names/descriptions/columns) stays hardcoded to the demo's two tables either way — **TODO**: real-DB schema/registry needs to be supplied once the actual device tables are known.
- **`rag_engine.py`**: structurally identical to `retrieval_pipeline_demo.py` — same 5 steps, same `GROUNDED_RESPONSE_PROMPT`. Only change: `Settings.llm` populated by `llm_factory` instead of the file's own `init_models()`. `HybridRetrievalStep(vector_index=None, ...)` stays `None` for now, using its built-in mock node fallback.
- **`ingestion_engine.py`**: same `IngestionPipelineDemo` class, `init_models()` calls replaced by `llm_factory`. `__main__` demo block moved to `scripts/run_ingestion.py`, unmodified in behavior (still runs the two hardcoded dummy NFHS/JJM documents) — with a `# TODO:` marking exactly where `SimpleDirectoryReader(input_dir=RAG_DOCS_PATH)` should replace `dummy_docs` once a real docs path is supplied.
- **`app/services/graph/builder.py`**: `StateGraph(ConversationState)`, adds `intent_classifier_node`, `rag_node`, `sql_node`; conditional edge from the classifier routes on `state["intent"]` to `"rag_node"` or `"sql_node"`; both terminal nodes → `END`; compiled with `MemorySaver()`.
- **`app/terminal/cli.py`**: because `rag_node` is async (`RetrievalPipeline.arun`) while `sql_node` is sync (`agent.chat`), the whole app runs under `asyncio.run(main())` and drives the graph with `graph.astream(input, config={"configurable": {"thread_id": "cli-session"}})`, printing each node's output as it completes.
- **`requirements.txt`**: `langgraph`, `llama-index-core`, `llama-index-llms-gemini`, `llama-index-embeddings-gemini`, `llama-index-llms-groq`, `qdrant-client`, `sqlalchemy`, `psycopg2-binary`, `python-dotenv`.
- **`.env`**: keeps existing `GEMINI_API_KEY`; adds commented placeholders for `GROQ_API_KEY`, `DATABASE_URL`, `RAG_DOCS_PATH`.

## What's explicitly NOT built yet

Real document paths for ingestion (dummy NFHS/JJM docs remain the default), a live vector index wired into `rag_node`, real-DB table registry/schema for `sql_engine.py` beyond the two demo tables, and LLM-based intent classification (keyword heuristic only).

## Setup & Run

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

`GEMINI_API_KEY` is already set in `.env` — sufficient to run as-is (Mock fallback also works with zero keys).

## Verification

1. Ask a RAG-sounding question ("what does the SOP say about device X") → routes to `rag_node`, runs the real 5-step pipeline against the built-in mock retrieval nodes, prints a real Gemini-synthesized answer grounded in that mock context.
2. Ask a SQL-sounding question ("show me the stunting and wasting percentages for Bihar") → routes to `sql_node`, runs the real `FunctionCallingAgentWorker` against the in-memory SQLite demo tables, prints the agent's answer plus the executed SQL.
3. Ask a follow-up in the same session → confirm prior turns are visible in state (`MemorySaver` threading works).
4. Confirms the core claim: a LangGraph orchestrator routing between real LlamaIndex-based RAG and NL-to-SQL components, streaming to a terminal, with conversation memory.
