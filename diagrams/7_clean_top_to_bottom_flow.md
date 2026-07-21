# Clean Professional Data Flow: Top to Bottom

```mermaid
graph TD
    A["👤 USER INPUT<br/>Query + session_id"] 
    
    B["💾 MEMORY LOAD<br/>DualLayerMemory.aget_all()"]
    
    C["📝 CHAT HISTORY<br/>All previous turns"]
    
    D["🎯 INTENT CLASSIFICATION<br/>RAG or SQL?"]
    
    E{{"🔀 ROUTING<br/>DECISION"}}
    
    F["🟢 RAG PATH<br/>Document Retrieval"]
    G["🔵 SQL PATH<br/>Database Query"]
    
    F1["1. Load History"]
    F2["2. Query Reformulation"]
    F3["3. Hybrid Search"]
    F4["4. Reranking"]
    F5["5. LLM Synthesis"]
    
    G1["1. Load History"]
    G2["2. Parse Intent"]
    G3["3. Table Selection"]
    G4["4. SQL Generation"]
    G5["5. Execute & Format"]
    
    H["🎯 RESPONSE GENERATED<br/>Both paths merge"]
    
    I["💾 PERSIST TO MEMORY<br/>DualLayerMemory.aput()"]
    
    J["📊 UPDATE CHAT STORE<br/>SimpleChatStore"]
    
    K["📸 SNAPSHOT CONTEXT<br/>Save workflow state"]
    
    L["✅ RETURN RESPONSE<br/>Display to user"]
    
    A --> B
    B --> C
    C --> D
    D --> E
    
    E -->|"Detected RAG keywords"| F
    E -->|"Detected SQL keywords"| G
    
    F --> F1
    F1 --> F2
    F2 --> F3
    F3 --> F4
    F4 --> F5
    
    G --> G1
    G1 --> G2
    G2 --> G3
    G3 --> G4
    G4 --> G5
    
    F5 --> H
    G5 --> H
    
    H --> I
    I --> J
    J --> K
    K --> L
    
    style A fill:#0ea5e9,stroke:#0369a1,stroke-width:3px,color:#fff
    style B fill:#a78bfa,stroke:#6d28d9,stroke-width:2px,color:#fff
    style C fill:#a78bfa,stroke:#6d28d9,stroke-width:2px,color:#fff
    style D fill:#fbbf24,stroke:#d97706,stroke-width:2px,color:#000
    style E fill:#fbbf24,stroke:#d97706,stroke-width:3px,color:#000,font-weight:bold
    
    style F fill:#86efac,stroke:#15803d,stroke-width:2px,color:#000
    style G fill:#7dd3fc,stroke:#0369a1,stroke-width:2px,color:#000
    
    style F1 fill:#dcfce7,stroke:#22c55e,stroke-width:1px,color:#000
    style F2 fill:#dcfce7,stroke:#22c55e,stroke-width:1px,color:#000
    style F3 fill:#dcfce7,stroke:#22c55e,stroke-width:1px,color:#000
    style F4 fill:#dcfce7,stroke:#22c55e,stroke-width:1px,color:#000
    style F5 fill:#dcfce7,stroke:#22c55e,stroke-width:1px,color:#000
    
    style G1 fill:#bfdbfe,stroke:#0284c7,stroke-width:1px,color:#000
    style G2 fill:#bfdbfe,stroke:#0284c7,stroke-width:1px,color:#000
    style G3 fill:#bfdbfe,stroke:#0284c7,stroke-width:1px,color:#000
    style G4 fill:#bfdbfe,stroke:#0284c7,stroke-width:1px,color:#000
    style G5 fill:#bfdbfe,stroke:#0284c7,stroke-width:1px,color:#000
    
    style H fill:#fbbf24,stroke:#d97706,stroke-width:3px,color:#000,font-weight:bold
    
    style I fill:#a78bfa,stroke:#6d28d9,stroke-width:2px,color:#fff
    style J fill:#a78bfa,stroke:#6d28d9,stroke-width:2px,color:#fff
    style K fill:#a78bfa,stroke:#6d28d9,stroke-width:2px,color:#fff
    
    style L fill:#0ea5e9,stroke:#0369a1,stroke-width:3px,color:#fff
```

---

## 📊 Clean Data Flow Overview

| Layer | Component | Operation |
|-------|-----------|-----------|
| **1. INPUT** | User Terminal | Query with session_id |
| **2. MEMORY** | DualLayerMemory | Load chat history |
| **3. CLASSIFICATION** | Intent Classifier | Detect RAG or SQL |
| **4. ROUTING** | Router | Split to appropriate path |
| **5. RAG PATH** | RetrievalPipeline | 5-step document retrieval |
| **5. SQL PATH** | FunctionAgent | NL-to-SQL conversion |
| **6. CONVERGENCE** | Response Merge | Both paths combine |
| **7. PERSISTENCE** | Memory Save | Update chat store & state |
| **8. OUTPUT** | User Response | Display final answer |

---

## 🔄 Single Turn Flow (RAG Example)

```
User: "How many devices are offline?"
    ↓
Load Memory: history = [Turn1, Turn2, ...] (if any)
    ↓
Classify: "devices" → RAG detected
    ↓
RAG Pipeline (5 Steps):
  1. Reformulate: Clean query
  2. Hybrid Search: Dense + keyword
  3. Rerank: Score results
  4. Synthesize: LLM generates answer
  5. Format: Return response
    ↓
Save to Memory: "Your question + Assistant response"
    ↓
User sees: "Based on the data, 5 devices are offline"
```

---

## 🔄 Multi-Turn Example (Turn 1 → Turn 2)

### **Turn 1: "My name is Alice"**
```
Input: "My name is Alice"
Memory: [] (empty)
Path: RAG (story/introduction)
Response: "Nice to meet you, Alice!"
Save: [User_msg, Assistant_response]
```

### **Turn 2: "What's my name?"**
```
Input: "What's my name?"
Memory: [Turn1_user, Turn1_assistant] ✅ SEES TURN 1!
Path: RAG (memory question)
Response: "Your name is Alice" (from Turn 1)
Save: [Turn1_*, Turn2_user, Turn2_assistant]
```

---

## ✨ Key Features

✅ **Clean Vertical Flow** — Top to bottom, easy to follow
✅ **Color Coded** — Blue (Input/Output), Purple (Memory), Yellow (Decision), Green (RAG), Light Blue (SQL)
✅ **Both Paths** — RAG and SQL branches shown in parallel
✅ **All 8 Layers** — From user input to final response
✅ **Professional** — Corporate-ready visualization
✅ **Mermaid Native** — Renders perfectly in GitHub & VS Code

---

## 📌 How It Works

1. **User provides query** with their session ID
2. **Memory loads** all previous conversation turns
3. **Classification** detects if query is about documents (RAG) or data (SQL)
4. **Router** splits execution to the appropriate path
5. **Path executes** with full chat history visible to LLM
6. **Response merges** from whichever path ran
7. **Memory persists** the new user message + assistant response
8. **User sees** the final response, ready for Turn 2

**Same framework throughout** → Better tracing, cleaner observability, single source of truth.
