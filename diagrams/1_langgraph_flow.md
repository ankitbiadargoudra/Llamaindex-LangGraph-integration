# LangGraph Orchestration Flow

```mermaid
graph TD
    A["👤 User Input Query"] -->|"thread_id: user-123"| B["🔄 Intent Classifier Node"]
    
    B -->|"Conditional Edge"| C{{"Router<br/>RAG or SQL?"}}
    
    C -->|"intent == RAG"| D["🟢 RAG Node<br/>(RetrievalPipeline)"]
    C -->|"intent == SQL"| E["🔵 SQL Node<br/>(FunctionAgent)"]
    
    D -->|"Response"| F["💾 MemorySaver<br/>Checkpoint"]
    E -->|"Response"| F
    
    F -->|"Auto-save state<br/>with thread_id"| G["✅ User Response<br/>(Output)"]
    
    F -.->|"Next turn:<br/>Auto-load messages"| B
    
    style A fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
    style B fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
    style C fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style D fill:#dcfce7,stroke:#22c55e,stroke-width:2px,color:#166534
    style E fill:#bfdbfe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    style F fill:#fef3c7,stroke:#f59e0b,stroke-width:2px,color:#92400e
    style G fill:#dbeafe,stroke:#3b82f6,stroke-width:2px,color:#1e3a8a
```

## Key Features

- **Automatic State Threading**: LangGraph automatically threads conversation state via `thread_id`
- **MemorySaver Checkpointing**: Every step creates a checkpoint automatically
- **Conditional Routing**: Intelligent router directs to RAG or SQL based on intent
- **Multi-turn Memory**: Previous messages auto-loaded on next turn via checkpoint
- **Framework**: LangGraph orchestrates, LlamaIndex executes (RAG/SQL)
