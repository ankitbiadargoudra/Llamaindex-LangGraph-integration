# Multi-Turn Memory — Visual Flow Diagram

## What Multi-Turn Means (Simple)

```
Turn 1:  User talks   →  Agent responds
Turn 2:  User talks   →  Agent responds (remembers Turn 1)
Turn 3:  User talks   →  Agent responds (remembers Turn 1 & 2)

The agent "remembers" = the conversation history is stored somewhere
```

---

## Real Example: 3-Turn Conversation

```
╔═══════════════════════════════════════════════════════════════╗
║ TURN 1: Introduction                                          ║
╠═══════════════════════════════════════════════════════════════╣
║ User:      "Hi, my name is Alice"                             ║
║ Agent:     "Nice to meet you, Alice!"                         ║
║                                                               ║
║ Memory after Turn 1:                                          ║
║ ┌─────────────────────────────────┐                           ║
║ │ [                               │                           ║
║ │   User:      "Hi, my name..."  │                           ║
║ │   Assistant: "Nice to meet..." │                           ║
║ │ ]                               │                           ║
║ └─────────────────────────────────┘                           ║
╚═══════════════════════════════════════════════════════════════╝
         ↓

╔═══════════════════════════════════════════════════════════════╗
║ TURN 2: Add Info                                              ║
╠═══════════════════════════════════════════════════════════════╣
║ User:      "My favorite color is blue"                        ║
║ Agent:     "Blue is a nice color, Alice!"                     ║
║            ↑ Agent remembers Alice from Turn 1                ║
║                                                               ║
║ Memory after Turn 2:                                          ║
║ ┌────────────────────────────────────────┐                    ║
║ │ [                                      │                    ║
║ │   User:      "Hi, my name..."         │                    ║
║ │   Assistant: "Nice to meet..."        │                    ║
║ │   User:      "My favorite color..."   │                    ║
║ │   Assistant: "Blue is nice, Alice..." │                    ║
║ │ ]                                      │                    ║
║ └────────────────────────────────────────┘                    ║
╚═══════════════════════════════════════════════════════════════╝
         ↓

╔═══════════════════════════════════════════════════════════════╗
║ TURN 3: Recall Previous                                       ║
╠═══════════════════════════════════════════════════════════════╣
║ User:      "Remind me what I told you"                        ║
║ Agent:     "You're Alice and your favorite color is blue"     ║
║            ↑ Agent sees ALL previous turns                    ║
║                                                               ║
║ Memory after Turn 3 (keeps growing):                          ║
║ ┌────────────────────────────────────────┐                    ║
║ │ [                                      │                    ║
║ │   User:      "Hi, my name..."         │                    ║
║ │   Assistant: "Nice to meet..."        │                    ║
║ │   User:      "My favorite color..."   │                    ║
║ │   Assistant: "Blue is nice, Alice..." │                    ║
║ │   User:      "Remind me what..."      │                    ║
║ │   Assistant: "You're Alice..."        │                    ║
║ │ ]                                      │                    ║
║ └────────────────────────────────────────┘                    ║
╚═══════════════════════════════════════════════════════════════╝
```

**Key Point**: Memory grows with each turn. Agent can see everything.

---

## How LangGraph Does It (Automatic ✅)

```
┌─────────────────────────────────────────────────────────────────┐
│ TURN 1                                                          │
│                                                                 │
│ User input: "My name is Alice"                                  │
│     ↓                                                            │
│ ┌──────────────────────────────────────────────────┐           │
│ │ LangGraph (via thread_id: "user-123")            │           │
│ │                                                  │           │
│ │ 1. Load from MemorySaver: [] (empty, first turn)│           │
│ │ 2. Add new message:       [alice_msg]           │           │
│ │ 3. Call agent             [alice_msg]           │           │
│ │ 4. Get response                                 │           │
│ │ 5. Save to MemorySaver:   [alice_msg, response] │           │
│ └──────────────────────────────────────────────────┘           │
│     ↓                                                            │
│ Agent responds: "Nice to meet you, Alice!"                      │
│ Memory saved: [turn1_user, turn1_assistant]                     │
└─────────────────────────────────────────────────────────────────┘
         ↓

┌─────────────────────────────────────────────────────────────────┐
│ TURN 2                                                          │
│                                                                 │
│ User input: "What's my name?"                                   │
│     ↓                                                            │
│ ┌──────────────────────────────────────────────────┐           │
│ │ LangGraph (via thread_id: "user-123")            │           │
│ │                                                  │           │
│ │ 1. Load from MemorySaver: [turn1_user, ...]  ✅│           │
│ │ 2. Add new message:       [turn1_*, turn2_user] │           │
│ │ 3. Call agent             [turn1_*, turn2_user] │           │
│ │    ↑ Agent sees Turn 1!                         │           │
│ │ 4. Get response                                 │           │
│ │ 5. Save to MemorySaver:   [turn1_*, turn2_*]    │           │
│ └──────────────────────────────────────────────────┘           │
│     ↓                                                            │
│ Agent responds: "Your name is Alice!"                           │
│ ✅ Correct! Remembered from Turn 1                             │
│ Memory saved: [turn1_user, turn1_asst, turn2_user, turn2_asst] │
└─────────────────────────────────────────────────────────────────┘

YOU DID NOTHING ✅
LangGraph handled everything automatically
```

---

## How LlamaIndex Works (Manual ⚠️)

```
┌─────────────────────────────────────────────────────────────────┐
│ TURN 1                                                          │
│                                                                 │
│ User input: "My name is Alice"                                  │
│     ↓                                                            │
│ ┌──────────────────────────────────────────────────┐           │
│ │ Your Code (You manage memory)                    │           │
│ │                                                  │           │
│ │ 1. history = await memory.aget_all()             │           │
│ │    → [] (empty, first turn)                      │           │
│ │ 2. await memory.aput(ChatMessage(...))  ← YOU    │           │
│ │ 3. response = agent.run(                         │           │
│ │      "My name is Alice",                         │           │
│ │      chat_history=history  ← YOU PASS IT         │           │
│ │    )                                             │           │
│ │ 4. await memory.aput(response)  ← YOU SAVE       │           │
│ └──────────────────────────────────────────────────┘           │
│     ↓                                                            │
│ Agent responds: "Nice to meet you, Alice!"                      │
│ Memory saved: [turn1_user, turn1_assistant]  ← YOU DID THIS    │
└─────────────────────────────────────────────────────────────────┘
         ↓

┌─────────────────────────────────────────────────────────────────┐
│ TURN 2                                                          │
│                                                                 │
│ User input: "What's my name?"                                   │
│     ↓                                                            │
│ ┌──────────────────────────────────────────────────┐           │
│ │ Your Code (You manage memory)                    │           │
│ │                                                  │           │
│ │ 1. history = await memory.aget_all()      ← YOU  │           │
│ │    → [turn1_user, turn1_asst]                    │           │
│ │ 2. await memory.aput(ChatMessage(...))    ← YOU  │           │
│ │ 3. response = agent.run(                         │           │
│ │      "What's my name?",                          │           │
│ │      chat_history=history  ← YOU PASS IT         │           │
│ │      ↑ Agent SEES previous turn!                 │           │
│ │    )                                             │           │
│ │ 4. await memory.aput(response)  ← YOU SAVE       │           │
│ └──────────────────────────────────────────────────┘           │
│     ↓                                                            │
│ Agent responds: "Your name is Alice!"                           │
│ ✅ Works! But YOU had to manage memory                          │
│ Memory saved: [turn1_*, turn2_*]  ← YOU DID THIS  │
└─────────────────────────────────────────────────────────────────┘

YOU MANAGE EVERYTHING ⚠️
5+ lines of code per turn to manage memory
```

---

## What You Actually Do (In Your Project)

```
┌──────────────────────────────────────────────────────────────────┐
│ YOUR CURRENT APPROACH (HYBRID)                                   │
│ ═══════════════════════════════════════════════════════════════ │
│                                                                  │
│ Turn 1:                                                          │
│ ┌──────────────────────────────────────────────────┐            │
│ │ LangGraph (Terminal Input)                       │            │
│ │                                                  │            │
│ │ state = {                                        │            │
│ │   "messages": [                                  │            │
│ │     {"role": "user", "content": "..."}          │            │
│ │   ]                                              │            │
│ │ }                                                │            │
│ └──────────────────────────────────────────────────┘            │
│           ↓                                                      │
│ ┌──────────────────────────────────────────────────┐            │
│ │ sql_node.py                                      │            │
│ │                                                  │            │
│ │ # Convert LangGraph messages to LlamaIndex      │            │
│ │ chat_history = _to_llama_chat_history(          │            │
│ │   state["messages"]  ← From LangGraph           │            │
│ │ )                                                │            │
│ │                                                  │            │
│ │ # Pass to LlamaIndex agent                      │            │
│ │ response = await agent.run(                     │            │
│ │   query,                                         │            │
│ │   chat_history=chat_history  ← Manual pass      │            │
│ │ )                                                │            │
│ └──────────────────────────────────────────────────┘            │
│           ↓                                                      │
│ ┌──────────────────────────────────────────────────┐            │
│ │ LangGraph (MemorySaver)                          │            │
│ │                                                  │            │
│ │ Automatically saves response                     │            │
│ │ Messages now: [turn1_user, turn1_asst]          │            │
│ └──────────────────────────────────────────────────┘            │
│                                                                  │
│ Turn 2:                                                          │
│ ┌──────────────────────────────────────────────────┐            │
│ │ LangGraph (Terminal Input)                       │            │
│ │                                                  │            │
│ │ state = {                                        │            │
│ │   "messages": [                                  │            │
│ │     {"role": "user", "content": "Turn 1..."},  │            │
│ │     {"role": "assistant", "content": "..."},   │            │
│ │     {"role": "user", "content": "Turn 2..."}   │            │
│ │   ]  ← AUTO-LOADED FROM TURN 1                 │            │
│ │ }                                                │            │
│ └──────────────────────────────────────────────────┘            │
│           ↓                                                      │
│ ┌──────────────────────────────────────────────────┐            │
│ │ sql_node.py                                      │            │
│ │                                                  │            │
│ │ chat_history = _to_llama_chat_history(          │            │
│ │   state["messages"]  ← INCLUDES TURN 1!        │            │
│ │ )                                                │            │
│ │                                                  │            │
│ │ response = await agent.run(                     │            │
│ │   query,                                         │            │
│ │   chat_history=chat_history                     │            │
│ │   ↑ Agent sees Turn 1 AND Turn 2 messages      │            │
│ │ )                                                │            │
│ └──────────────────────────────────────────────────┘            │
│           ↓                                                      │
│ ┌──────────────────────────────────────────────────┐            │
│ │ LangGraph (MemorySaver)                          │            │
│ │                                                  │            │
│ │ Automatically saves response                     │            │
│ │ Messages now: [turn1_*, turn2_*]                │            │
│ └──────────────────────────────────────────────────┘            │
│                                                                  │
│ ✅ BEST OF BOTH:                                                │
│    - LangGraph auto-saves/loads (simple)                        │
│    - LlamaIndex sees full history (powerful)                    │
│    - You write minimal code                                     │
│                                                                  │
│ 🏆 OPTIMAL SOLUTION FOR MULTI-TURN                             │
└──────────────────────────────────────────────────────────────────┘
```

---

## The Comparison Table (Visual)

```
┌──────────────────┬────────────────────────────┬──────────────────┐
│                  │ LangGraph                  │ LlamaIndex       │
├──────────────────┼────────────────────────────┼──────────────────┤
│ Turn 1: User     │ state = {messages: [...]}  │ ❌ Memory empty  │
│ sends message    │ LangGraph: auto-saves ✅   │                  │
├──────────────────┼────────────────────────────┼──────────────────┤
│ Turn 2: User     │ LangGraph:                 │ You:             │
│ sends message    │ 1. auto-loads ✅           │ 1. load() ⚠️      │
│                  │ 2. sees Turn 1 ✅          │ 2. save() ⚠️      │
│                  │ 3. auto-saves ✅           │ 3. pass() ⚠️      │
├──────────────────┼────────────────────────────┼──────────────────┤
│ Code per turn    │ 0 lines (automatic)        │ 5+ lines (manual)│
│                  │ ✅ Simple                  │ ⚠️ Complex       │
├──────────────────┼────────────────────────────┼──────────────────┤
│ Effort required  │ None                       │ Moderate         │
│                  │ ✅ Easy                    │ ⚠️ Manual work   │
└──────────────────┴────────────────────────────┴──────────────────┘
```

---

## Why Your Current Approach Is Perfect

```
YOU (Terminal)
    ↓
LANGGRAPH (Orchestrator)
├─ Loads previous messages ✅ (automatic)
├─ Passes to sql_node
│
SQL_NODE (Converter)
├─ Converts to LlamaIndex format
├─ Passes to agent ← MANUAL but minimal
│
LLAMAINDEX AGENT (Query Executor)
├─ Sees full history ✅
├─ Executes query
│
LANGGRAPH (Saver)
└─ Saves response ✅ (automatic)

Result:
✅ Multi-turn memory works
✅ Minimal manual code
✅ Clean separation: LG orchestrates, LI executes
✅ No blocker, just "manual" for LI's part only
```

---

## Bottom Line

**Multi-turn memory** = Conversation history that grows with each turn

**Why ⚠️ "Manual" in LlamaIndex**:
- LangGraph auto-manages via MemorySaver ✅
- LlamaIndex requires you to manually pass history ⚠️

**In your project**:
- You're already doing this correctly ✅
- LangGraph saves/loads automatically
- sql_node just passes the history to agent
- Minimal manual work

**Should you change?**
- No. Keep current approach.
- It's optimal for multi-turn memory.
