# F8 Conversational AI POC — LangGraph + LlamaIndex

## What this is

A proof-of-concept for the AV Device Intelligence Platform's **Conversational AI (F8)** feature (Micron / In Time Tec). It proves out the architecture in [`LlamaIndex_LangGraph_Exploration.docx`](./LlamaIndex_LangGraph_Exploration.docx):

- **LangGraph** owns orchestration — routes each question, keeps conversation state, streams output to the terminal.
- **LlamaIndex** owns retrieval and NL-to-SQL — it does the actual RAG search and database querying, called from inside LangGraph's nodes.
- **Plain Python** owns anything that's just business logic (SQL safety checks, DB connections).

The graph has 3 nodes:

```
intent_classifier_node → rag_node    (document/SOP questions)
                        → sql_node    (analytics/"how many"/"total" questions)
```

Full design rationale and decisions are in [`SETUP.md`](./SETUP.md). This file is about **running it** and **what to plug in next**.

## Prerequisites

- Python 3.11 or 3.12
- One of: a [Google AI Studio](https://aistudio.google.com/) Gemini API key (free tier works, see the model note below), a [Groq](https://console.groq.com/) API key, or an [OpenRouter](https://openrouter.ai/) API key

## Setup

### Windows (PowerShell or cmd)

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

> **If `python` isn't found**: Windows sometimes ships a Microsoft Store alias that shadows a real install. Check with `where.exe python`, or find your install under `%LocalAppData%\Programs\Python\PythonXXX\python.exe` and use its full path for the `venv` step above (e.g. `C:\Users\<you>\AppData\Local\Programs\Python\Python312\python.exe -m venv venv`). Once the venv exists, `venv\Scripts\python.exe` and `venv\Scripts\pip.exe` work regardless.

### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configure environment

Copy `.env.example` to `.env` if you don't already have one, and fill in:

| Variable | Required? | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | one of Gemini/Groq/OpenRouter required | Top-priority provider. Powers both the LLM and embedding model via `app/services/llm/llm_factory.py` |
| `GROQ_API_KEY` | optional | Used only if `GEMINI_API_KEY` is unset. Groq has no embedding endpoint, so embeddings fall back to a mock in that case (see [What's still missing](#whats-still-missing--resources-to-add)) |
| `OPENROUTER_API_KEY` | optional | Used only if neither `GEMINI_API_KEY` nor `GROQ_API_KEY` is set. Same embedding caveat as Groq — OpenRouter has no embedding endpoint either |
| `GEMINI_MODEL` | optional | Defaults to `models/gemini-flash-lite-latest`. Override if you want a different Gemini model — see the quota note below |
| `GEMINI_EMBED_MODEL` | optional | Defaults to `models/gemini-embedding-001` |
| `OPENROUTER_MODEL` | optional | Defaults to `openai/gpt-oss-20b:free` — see the OpenRouter note below |
| `DATABASE_URL` | optional | DB for `sql_node`. Defaults to `sqlite:///./data/devices.db` — run `python scripts/build_device_db.py` once to create it. Unset = falls back to an equivalent in-memory SQLite DB with the same schema |
| `RAG_DOCS_PATH` | optional | Folder `rag_node` ingests from on first RAG query. Defaults to `./docs` (the Neat/Poly/Crestron SOPs). Unset = falls back to mock retrieval results |

If none of `GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY` are set, everything still runs against `MockLLM`/`MockEmbedding` — useful for checking the graph wiring itself with zero API calls, but the SQL agent specifically needs a real function-calling LLM to work at all.

Run `python scripts/check_llm_connections.py` any time to verify every key you've set actually connects — it tests each configured provider independently (not just whichever one the app would pick first).

> **Gemini model note**: this project's Gemini key returned a hard 0-quota error on `gemini-2.0-flash` and `text-embedding-004` specifically (not the whole key) — that's why the defaults above point at `gemini-flash-lite-latest` / `gemini-embedding-001` instead. If you're using a different key and want to try other models, just override `GEMINI_MODEL` / `GEMINI_EMBED_MODEL` in `.env`.

> **OpenRouter model note**: free-tier model slugs on OpenRouter churn and get upstream-rate-limited often — `meta-llama/llama-3.3-70b-instruct:free` and `qwen/qwen3-next-80b-a3b-instruct:free` both 429'd in testing. `openai/gpt-oss-20b:free` responded cleanly and supports tool calling. If it starts failing, check `https://openrouter.ai/models?max_price=0` for current free models and override `OPENROUTER_MODEL`.

## Run

Windows:
```powershell
venv\Scripts\python.exe main.py
```

Linux / macOS:
```bash
venv/bin/python main.py
```

(Or `python main.py` / `python3 main.py` with the venv activated.)

You'll get a terminal prompt:
```
You: what does the SOP say about stunting in Bihar
[routed to: rag]
Assistant: ...

You: how many devices are offline
[routed to: sql]
Assistant: ...
```
Ctrl+C to exit. Conversation history persists across turns within one run (in-memory only — restarting `main.py` starts a fresh session). See [`TEST_QUERIES.md`](./TEST_QUERIES.md) for a ready-made set of questions, verified against this exact seed data, to confirm both paths (and multi-turn memory) actually work.

## Current content — real, not mock

- **RAG corpus** (`docs/`): two SOP documents synthesized from the platform's reference docs — `neat_device_fleet_sop.md` and `poly_crestron_device_fleet_sop.md`. `rag_node` ingests these lazily on the first RAG question of a session (one-time ~5-10s cost) and retrieves against the real resulting vector index — not mock data.
- **SQL database** (`data/devices.db`): a `devices` / `rooms` / `events` schema mirroring the platform's real PostgreSQL data model (see SAD Section 5.4), seeded with 10 devices across 5 rooms and 8 events. Built by `python scripts/build_device_db.py` (re-run any time to reset it). `SqlAgentTools.registry` and the agent's system prompt in `sql_engine.py` are written for this schema.
- **Fallback**: with `DATABASE_URL`/`RAG_DOCS_PATH` unset, both paths still run — `MockDatabase` uses the identical devices/rooms/events schema in-memory, and `rag_node` falls back to `HybridRetrievalStep`'s built-in mock nodes.

## What's still missing / resources to add

### 1. Point at your real device database

Everything in `sql_engine.py` (registry, system prompt) is written against the demo `devices`/`rooms`/`events` schema in `data/devices.db`. To go from demo to real:
- Set `DATABASE_URL` in `.env` to your real connection string (e.g. `postgresql://user:password@host:5432/dbname`) — `get_database()` in `app/services/llamaindex/sql_engine.py` will connect via SQLAlchemy instead of SQLite.
- Update `SqlAgentTools.registry` in the same file to describe your real tables/columns instead of the demo schema.
- Add the DB driver your connection string needs to `requirements.txt` if it isn't Postgres (`psycopg2-binary` is already included).

### 2. Point at your real documents

Set `RAG_DOCS_PATH` in `.env` to your real docs folder (SOPs, manuals, runbooks). `rag_node` will ingest whatever's there instead of the two demo SOPs — no code change needed, since `get_or_build_vector_index()` in `rag_engine.py` already reads `SimpleDirectoryReader(input_dir=settings.rag_docs_path)`. Note ingestion is in-memory per process (Qdrant `:memory:`) — it re-ingests on every fresh `main.py` run; for a large real corpus you'd want a persistent vector store instead.

### 3. Extend multi-turn memory to the RAG path

Conversation history is wired into `sql_node` (`chat_history` passed to `FunctionAgent`, converted from LangGraph's message state — see `_to_llama_chat_history()` in `sql_node.py`), so SQL follow-ups like "what events happened on it?" resolve correctly. `rag_node` does **not** yet consume prior turns, so a RAG follow-up referencing an earlier answer won't resolve — this would need the retrieval pipeline's `QueryReformulationStep` to take conversation history into account, not just the current query.

### 4. Optional: additional/alternate LLM providers

`GROQ_API_KEY` and `OPENROUTER_API_KEY` are both supported as fallbacks in `llm_factory.py` if you'd rather use those than Gemini (priority order: Gemini → Groq → OpenRouter → Mock). Neither Groq nor OpenRouter has an embedding API — if you run without a Gemini key, embeddings silently fall back to `MockEmbedding`, which will make real RAG retrieval meaningless. There's a `# TODO` in `llm_factory.py` marking this.

## Project structure

```
main.py                            # entrypoint
docs/                               # RAG corpus — Neat/Poly/Crestron device SOPs
data/devices.db                     # SQLite device DB — built by scripts/build_device_db.py
app/
  config/settings.py               # all env vars read here
  services/
    llm/llm_factory.py             # Gemini -> Groq -> OpenRouter -> Mock provider selection
    llamaindex/
      rag_engine.py                 # RAG pipeline (5 steps) + lazy ingestion — used by rag_node
      sql_engine.py                 # NL-to-SQL agent, registry, system prompt, DB connection — used by sql_node
      ingestion_engine.py           # chunking/embedding/vector-store write
      device_seed_data.py           # shared schema + seed rows (devices/rooms/events)
    graph/
      state.py                      # shared LangGraph state shape
      builder.py                     # wires the 3-node graph + MemorySaver
      nodes/                         # one file per node
  terminal/cli.py                   # the terminal chat loop
scripts/
  build_device_db.py                # (re)builds data/devices.db from device_seed_data.py
  run_ingestion.py                  # manual standalone ingestion inspector — not called by the graph
  check_llm_connections.py          # tests every configured provider independently
TEST_QUERIES.md                     # verified example queries for both paths + multi-turn memory
```
