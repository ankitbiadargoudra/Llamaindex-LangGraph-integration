# Detailed RAG & SQL Data Flow

```mermaid
graph TB
    START["👤 User Query"]
    
    START --> CLASSIFY["@step: Classify<br/>(Load chat history)"]
    
    CLASSIFY -->|"RAG Keywords Detected"| RAGPATH["🟢 RAG Path"]
    CLASSIFY -->|"SQL Keywords Detected"| SQLPATH["🔵 SQL Path"]
    
    subgraph RAG_FLOW["📚 RAG Data Flow"]
        RAG1["1. Load chat history<br/>from DualLayerMemory"]
        RAG2["2. RetrievalPipeline<br/>- Reformulate query<br/>- Hybrid search<br/>- Rerank results<br/>- Synthesize response"]
        RAG3["3. Vector Store Query<br/>pgvector/Qdrant"]
        RAG4["4. LLM Synthesis<br/>(Generate response)"]
        RAG5["5. Save to memory<br/>await memory.aput()"]
        
        RAG1 --> RAG2
        RAG2 --> RAG3
        RAG3 -->|"Retrieved docs"| RAG2
        RAG2 --> RAG4
        RAG4 --> RAG5
    end
    
    subgraph SQL_FLOW["🔍 SQL Data Flow"]
        SQL1["1. Load chat history<br/>from DualLayerMemory"]
        SQL2["2. FunctionAgent<br/>- Parse intent<br/>- Semantic table select<br/>- Generate SQL<br/>- Validate query"]
        SQL3["3. SQL Database Query<br/>(Device data tables)"]
        SQL4["4. Format Results<br/>(Text/JSON)"]
        SQL5["5. Save to memory<br/>await memory.aput()"]
        
        SQL1 --> SQL2
        SQL2 --> SQL3
        SQL3 -->|"Query results"| SQL2
        SQL2 --> SQL4
        SQL4 --> SQL5
    end
    
    RAGPATH --> RAG_FLOW
    SQLPATH --> SQL_FLOW
    
    RAG5 --> OUTPUT["✅ Response to User"]
    SQL5 --> OUTPUT
    
    style START fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
    style CLASSIFY fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style RAGPATH fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style SQLPATH fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style OUTPUT fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
    
    style RAG1 fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG2 fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG3 fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG4 fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG5 fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    
    style SQL1 fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL2 fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL3 fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL4 fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL5 fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
```

## RAG Path Details

### Step 1: Load Chat History
```python
history = await memory.aget_all()
# Returns: [Turn1_user, Turn1_asst, Turn2_user, ...]
```

### Step 2: RetrievalPipeline (5 Steps)
1. **Query Reformulation** → Clean up user query
2. **Hybrid Retrieval** → Dense + BM25 search
3. **Reranking** → Score and filter results
4. **Synthesis Prompt** → Inject retrieved docs
5. **Response** → LLM generates answer

### Step 3-4: Vector Store & LLM
- Query pgvector/Qdrant for semantic matches
- LLM synthesizes response grounded in docs

### Step 5: Persist to Memory
```python
await memory.aput(ChatMessage(role="assistant", content=response))
```

---

## SQL Path Details

### Step 1: Load Chat History
```python
history = await memory.aget_all()
# Returns: [Turn1_user, Turn1_asst, Turn2_user, ...]
```

### Step 2: FunctionAgent (NL-to-SQL)
1. **Parse Intent** → Understand what user wants
2. **Table Selection** → Which tables are relevant?
3. **SQL Generation** → Convert to SQL query
4. **Validation** → Check syntax & safety

### Step 3-4: Database & Formatting
- Execute query on device data tables
- Format results (JSON or natural language)

### Step 5: Persist to Memory
```python
await memory.aput(ChatMessage(role="assistant", content=response))
```

---

## Key Observations

| Aspect | RAG | SQL |
|--------|-----|-----|
| **Memory Start** | Load history | Load history |
| **Main Engine** | RetrievalPipeline (5 steps) | FunctionAgent (NL-to-SQL) |
| **Data Source** | Vector Store | SQL Database |
| **Response Type** | Synthesized text | Query results |
| **Memory End** | Save response | Save response |
| **Code Framework** | LlamaIndex only | LlamaIndex only |

Both paths are **100% LlamaIndex** → cleaner architecture, better observability.
