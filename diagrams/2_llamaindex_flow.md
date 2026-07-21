# LlamaIndex Event-Based Workflow

```mermaid
graph TD
    A["👤 User Input Query"] -->|"session_id: user-123"| B["DualLayerMemory<br/>Load History"]
    
    B -->|"history: List[ChatMessage]"| C["📤 @step: Classify<br/>(StartEvent)"]
    
    C -->|"Returns Union Event"| D{{"Event Router<br/>RagBranch or<br/>SqlBranch?"}}
    
    D -->|"RagBranch"| E["🟢 @step: Handle RAG<br/>(RetrievalPipeline)"]
    D -->|"SqlBranch"| F["🔵 @step: Handle SQL<br/>(FunctionAgent)"]
    
    E -->|"Response"| G["💾 DualLayerMemory<br/>Save Response"]
    F -->|"Response"| G
    
    G -->|"await memory.aput()"| H["✅ User Response<br/>(Output)"]
    
    G -.->|"Next turn:<br/>Manual load<br/>await memory.aget_all()"| B
    
    style A fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
    style B fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style C fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style D fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style E fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style F fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style G fill:#f3e8ff,stroke:#a855f7,stroke-width:2px,color:#6b21a8
    style H fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
```

## Key Features

- **Event-Based Routing**: Uses event type unions (RagBranch, SqlBranch) for routing
- **Manual Memory Management**: DualLayerMemory handles chat history explicitly
- **Single Framework**: All orchestration stays within LlamaIndex Workflow
- **Explicit Control**: Every memory operation is visible in code
- **Multi-turn Memory**: Manually load/save on each turn (1 line per operation)
- **Framework**: LlamaIndex owns everything (orchestration + execution)
