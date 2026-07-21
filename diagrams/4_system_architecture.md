# Complete System Architecture: LlamaIndex Pure Approach

```mermaid
graph TB
    subgraph INPUT["📥 INPUT LAYER"]
        USER["👤 User Terminal/CLI<br/>(Interactive Session)"]
    end
    
    subgraph ORCHESTRATION["🎯 ORCHESTRATION LAYER<br/>(LlamaIndex Pure)"]
        WF["Workflow Engine<br/>Event-Based Router"]
        CTX["Context Manager<br/>State Snapshots"]
        MEM["DualLayerMemory<br/>Chat + Snapshots"]
    end
    
    subgraph PROCESSING["⚙️ PROCESSING LAYER<br/>(LlamaIndex RAG + SQL)"]
        CLASS["@step: Classify<br/>(Intent Detection)"]
        RAG["@step: Handle RAG<br/>RetrievalPipeline"]
        SQL["@step: Handle SQL<br/>FunctionAgent"]
    end
    
    subgraph DATA["💾 DATA LAYER<br/>(Persistence)"]
        MEMORY["SimpleChatStore<br/>(Chat History JSON)"]
        VSTORE["Vector Store<br/>(pgvector/Qdrant)"]
        SQLDB["SQL Database<br/>(Device Data)"]
    end
    
    subgraph OUTPUT["📤 OUTPUT LAYER"]
        RESPONSE["Response to User"]
    end
    
    USER -->|"Query + session_id"| WF
    
    WF -->|"Load state"| MEM
    MEM -->|"Load history"| MEMORY
    WF -->|"Classify intent"| CLASS
    
    CLASS -->|"RAG Event"| RAG
    CLASS -->|"SQL Event"| SQL
    
    RAG -->|"Search query"| VSTORE
    VSTORE -->|"Retrieved docs"| RAG
    RAG -->|"Response"| WF
    
    SQL -->|"NL-to-SQL"| SQLDB
    SQLDB -->|"Query results"| SQL
    SQL -->|"Response"| WF
    
    WF -->|"Save response"| MEM
    MEM -->|"Append message"| MEMORY
    
    WF -->|"Snapshot state"| CTX
    CTX -->|"Store context"| MEMORY
    
    WF -->|"User response"| RESPONSE
    RESPONSE -->|"Display"| USER
    
    style INPUT fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style USER fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    
    style ORCHESTRATION fill:#f3e8ff,stroke:#a855f7,stroke-width:2px
    style WF fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style CTX fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style MEM fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    
    style PROCESSING fill:#fef3c7,stroke:#f59e0b,stroke-width:2px
    style CLASS fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style RAG fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style SQL fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    
    style DATA fill:#f5f3ff,stroke:#8b5cf6,stroke-width:2px
    style MEMORY fill:#ede9fe,stroke:#8b5cf6,stroke-width:2px,color:#6b21a8
    style VSTORE fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style SQLDB fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    
    style OUTPUT fill:#e0f2fe,stroke:#0284c7,stroke-width:2px
    style RESPONSE fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
```

## Architecture Breakdown

### 📥 INPUT LAYER
- **User Terminal/CLI**: Interactive session with persistent `session_id`
- Single entry point for all queries

### 🎯 ORCHESTRATION LAYER (LlamaIndex)
- **Workflow Engine**: Event-based router using @step decorators
- **Context Manager**: Stores and retrieves workflow state snapshots
- **DualLayerMemory**: Manages both chat history and context persistence

### ⚙️ PROCESSING LAYER (LlamaIndex Native)
- **@step: Classify**: Intent detection → routes to RAG or SQL
- **@step: Handle RAG**: RetrievalPipeline for document search
- **@step: Handle SQL**: FunctionAgent for NL-to-SQL queries

### 💾 DATA LAYER (Persistent Storage)
- **SimpleChatStore (JSON)**: Chat history persistence
- **Vector Store**: pgvector/Qdrant for semantic search
- **SQL Database**: Live device data

### 📤 OUTPUT LAYER
- Response formatted and returned to user

## Data Flow (Single Framework)
```
User Query
    ↓
Workflow (load state)
    ↓
Intent Classifier (event)
    ↓
RAG or SQL Branch
    ↓
LlamaIndex Processing
    ↓
DualLayerMemory (save)
    ↓
User Response
```

## Benefits of This Architecture
- ✅ **Single Framework**: All events/steps speak LlamaIndex
- ✅ **Better Observability**: No framework boundary crossings
- ✅ **Explicit Control**: Every operation is visible
- ✅ **Clean Tracing**: Event-based logging throughout
- ✅ **Maintainable**: Fewer dependencies, clearer code paths
