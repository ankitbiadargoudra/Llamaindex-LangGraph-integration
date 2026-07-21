# Complete Data Flow: Top to Bottom

```mermaid
graph TD
    START["👤 USER INPUT<br/>Query + session_id"]
    
    START --> MEMORY_LOAD["💾 LOAD MEMORY<br/>DualLayerMemory.aget_all()"]
    
    MEMORY_LOAD --> HISTORY["📝 CHAT HISTORY<br/>[Turn1_user, Turn1_asst, ...]"]
    
    HISTORY --> CLASSIFY["🎯 CLASSIFY INTENT<br/>@step: Classify<br/>Detect RAG or SQL"]
    
    CLASSIFY --> ROUTER{{"🔀 ROUTER<br/>Which path?"}}
    
    ROUTER -->|"RAG Keywords"| RAG_START["🟢 RAG PATH STARTS"]
    ROUTER -->|"SQL Keywords"| SQL_START["🔵 SQL PATH STARTS"]
    
    %% RAG PATH
    RAG_START --> RAG_LOAD["📋 Load chat history"]
    RAG_LOAD --> RAG_REFORM["1️⃣ Query Reformulation<br/>Clean & optimize query"]
    RAG_REFORM --> RAG_SEARCH["2️⃣ Hybrid Search<br/>Dense + Keyword search"]
    RAG_SEARCH --> VSTORE["🔍 VECTOR STORE<br/>pgvector/Qdrant"]
    VSTORE -->|"Retrieved Documents"| RAG_RERANK["3️⃣ Reranking<br/>Score & filter results"]
    RAG_RERANK --> RAG_SYNTH["4️⃣ Response Synthesis<br/>LLM generate answer"]
    RAG_SYNTH --> RAG_FORMAT["5️⃣ Format Response"]
    
    %% SQL PATH
    SQL_START --> SQL_LOAD["📋 Load chat history"]
    SQL_LOAD --> SQL_PARSE["1️⃣ Parse Intent<br/>Understand user request"]
    SQL_PARSE --> SQL_TABLE["2️⃣ Semantic Table Select<br/>Which tables are needed?"]
    SQL_TABLE --> SQL_GEN["3️⃣ SQL Generation<br/>Convert NL to SQL"]
    SQL_GEN --> SQL_VAL["4️⃣ Validate Query<br/>Check syntax & safety"]
    SQL_VAL --> SQLDB["💻 SQL DATABASE<br/>Device data tables"]
    SQLDB -->|"Query Results"| SQL_FORMAT["5️⃣ Format Results<br/>Convert to text/JSON"]
    
    %% Converge paths
    RAG_FORMAT --> CONVERGE["🎯 RESPONSE READY"]
    SQL_FORMAT --> CONVERGE
    
    CONVERGE --> MEMORY_SAVE["💾 SAVE TO MEMORY<br/>await memory.aput()"]
    
    MEMORY_SAVE --> STORE["📝 PERSIST CHAT STORE<br/>SimpleChatStore (JSON)"]
    
    STORE --> CONTEXT_SNAP["📸 SNAPSHOT CONTEXT<br/>Save workflow state"]
    
    CONTEXT_SNAP --> OUTPUT["✅ RETURN RESPONSE<br/>Display to user"]
    
    OUTPUT --> END["👤 USER SEES RESPONSE"]
    
    %% Styling
    style START fill:#dbeafe,stroke:#3b82f6,stroke-width:3px,color:#1e3a8a,font-weight:bold
    
    style MEMORY_LOAD fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style HISTORY fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    
    style CLASSIFY fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style ROUTER fill:#fef3c7,stroke:#f59e0b,stroke-width:3px,color:#92400e,font-weight:bold
    
    style RAG_START fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534,font-weight:bold
    style RAG_LOAD fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG_REFORM fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG_SEARCH fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style VSTORE fill:#86efac,stroke:#22c55e,stroke-width:2px,color:#166534,font-weight:bold
    style RAG_RERANK fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG_SYNTH fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style RAG_FORMAT fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    
    style SQL_START fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e,font-weight:bold
    style SQL_LOAD fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL_PARSE fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL_TABLE fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL_GEN fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQL_VAL fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style SQLDB fill:#7dd3fc,stroke:#0284c7,stroke-width:2px,color:#0c4a6e,font-weight:bold
    style SQL_FORMAT fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    
    style CONVERGE fill:#fef3c7,stroke:#f59e0b,stroke-width:3px,color:#92400e,font-weight:bold
    
    style MEMORY_SAVE fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style STORE fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style CONTEXT_SNAP fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    
    style OUTPUT fill:#dbeafe,stroke:#3b82f6,stroke-width:3px,color:#1e3a8a,font-weight:bold
    style END fill:#dbeafe,stroke:#3b82f6,stroke-width:3px,color:#1e3a8a,font-weight:bold
```

## 📊 Data Flow Breakdown

### **🔵 LAYER 1: INPUT**
```
👤 User provides: Query + session_id
Example: "How many devices are offline?" (session: user-123)
```

### **🟣 LAYER 2: MEMORY & HISTORY**
```
💾 DualLayerMemory loads previous turns
📝 Chat history is retrieved (Turn 1, Turn 2, etc.)
→ Agent will see context from previous conversation
```

### **🟡 LAYER 3: CLASSIFICATION**
```
🎯 Classify intent (RAG or SQL?)
🔀 Router decides which path to take
```

### **🟢 LAYER 4A: RAG PATH (Left Branch)**
```
1. Load chat history
2. Reformulate query (clean it up)
3. Hybrid search (dense + keyword)
4. Query vector store (pgvector/Qdrant)
5. Rerank results (score documents)
6. LLM synthesis (generate answer)
7. Format response
```

### **🔵 LAYER 4B: SQL PATH (Right Branch)**
```
1. Load chat history
2. Parse user intent
3. Semantic table selection
4. Generate SQL query
5. Validate query
6. Execute on device database
7. Format results
```

### **🟡 LAYER 5: CONVERGENCE**
```
🎯 Both paths produce response
→ Paths merge before persistence
```

### **🟣 LAYER 6: PERSISTENCE**
```
💾 Save response to memory
📝 Persist to SimpleChatStore (JSON)
📸 Snapshot workflow context
→ Ready for next turn
```

### **🔵 LAYER 7: OUTPUT**
```
✅ Return response to user
👤 User sees final answer
```

---

## 🔄 Multi-Turn Example

### **Turn 1: "My name is Alice"**
```
Input: "My name is Alice"
  ↓
Load Memory: history = [] (empty)
  ↓
Classify: RAG (storytelling keyword)
  ↓
RAG Path: Reformulate → Search → Retrieve docs → Synthesize
  ↓
Response: "Nice to meet you, Alice!"
  ↓
Save: memory = [user_msg, assistant_response]
```

### **Turn 2: "What is my name?"**
```
Input: "What is my name?"
  ↓
Load Memory: history = [Turn1_user, Turn1_assistant] ✅ SEES TURN 1!
  ↓
Classify: RAG (memory question)
  ↓
RAG Path: Uses context from Turn 1
  ↓
Response: "Your name is Alice" (from Turn 1)
  ↓
Save: memory = [Turn1_*, Turn2_user, Turn2_assistant]
```

---

## 📌 Key Points

| Stage | Framework | Operation |
|-------|-----------|-----------|
| Input | User | Provide query |
| Memory | LlamaIndex | Load history |
| Classify | LlamaIndex | Route decision |
| RAG | LlamaIndex | Search + Synthesize |
| SQL | LlamaIndex | Parse + Generate + Execute |
| Persist | LlamaIndex | Save state |
| Output | User | See response |

**Everything is LlamaIndex → Single framework, clean flow!**
