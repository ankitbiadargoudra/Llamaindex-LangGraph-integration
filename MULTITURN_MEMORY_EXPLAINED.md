# Multi-Turn Memory Explained — Simple & Complete

**For**: Understanding why LlamaIndex memory is "manual" and how to use it  
**Read time**: 10 minutes  
**Includes**: Examples, diagrams, working code

---

## What Is "Multi-Turn Memory"? (The Simple Version)

**Multi-turn** = Multiple back-and-forth messages (like a real conversation)

### Example: 3-Turn Conversation

```
Turn 1:
  User:      "My name is Alice"
  Assistant: "Nice to meet you, Alice!"

Turn 2:
  User:      "My favorite color is blue"
  Assistant: "Great! Blue is a nice color"

Turn 3:
  User:      "What's my name and favorite color?"
  Assistant: "Your name is Alice and your favorite color is blue"
```

**The Question**: How does the assistant remember Turn 1 and Turn 2 when answering Turn 3?

**Answer**: Multi-turn memory stores all previous messages so Turn 3 can see them.

---

## The Problem (Why It's Different Between LangGraph & LlamaIndex)

### LangGraph (Automatic ✅)

```python
# Turn 1
graph.invoke({"messages": [user_message_1]}, config={"thread_id": "user-123"})
↓
LangGraph automatically saves: [user_message_1, assistant_response_1]

# Turn 2
graph.invoke({"messages": [user_message_2]}, config={"thread_id": "user-123"})
↓
LangGraph automatically loads: [user_message_1, assistant_response_1, user_message_2, ...]

# Turn 3
graph.invoke({"messages": [user_message_3]}, config={"thread_id": "user-123"})
↓
✅ Agent sees ALL previous messages automatically
   "Oh, Alice said her favorite color is blue earlier"
```

**You don't do anything — LangGraph handles memory automatically via `thread_id`**

---

### LlamaIndex (Manual ⚠️)

```python
# Turn 1
agent.run("My name is Alice", memory=memory)
↓
❌ Agent doesn't automatically save to memory
   Even though you passed memory=

# Turn 2
agent.run("My favorite is blue", memory=memory)
↓
❌ Agent still doesn't know Alice's name
   Memory is empty (nothing was saved in Turn 1)

# Turn 3
agent.run("What's my name?", memory=memory)
↓
❌ "I don't know"
   Because Turn 1 and Turn 2 weren't saved to memory
```

**You have to manually save/load messages — LlamaIndex doesn't do it automatically**

---

## The Blocker Explained (Visual)

### LangGraph (Automatic)

```
┌────────────────────────────────────────────┐
│ Turn 1:                                    │
│ User: "My name is Alice"                   │
│                                            │
│ LangGraph: "Saving to memory..."           │
│ Memory: [alice_message]  ✅                │
└────────────────────────────────────────────┘
         ↓
┌────────────────────────────────────────────┐
│ Turn 2:                                    │
│ User: "What's my name?"                    │
│                                            │
│ LangGraph: "Loading from memory..."        │
│ Memory: [alice_message]  ✅                │
│                                            │
│ Agent: "Your name is Alice"                │
│ ✅ WORKS                                   │
└────────────────────────────────────────────┘
```

**LangGraph saves automatically. You don't do anything.**

---

### LlamaIndex (Manual)

```
┌────────────────────────────────────────────┐
│ Turn 1:                                    │
│ User: "My name is Alice"                   │
│                                            │
│ Agent: "Nice to meet you, Alice"           │
│                                            │
│ Memory: EMPTY  ❌                          │
│ (Agent didn't save it)                     │
└────────────────────────────────────────────┘
         ↓
┌────────────────────────────────────────────┐
│ Turn 2:                                    │
│ User: "What's my name?"                    │
│                                            │
│ Agent: (checks memory)                     │
│ Memory: EMPTY  ❌                          │
│                                            │
│ Agent: "I don't know"                      │
│ ❌ FAILS                                   │
└────────────────────────────────────────────┘
```

**LlamaIndex doesn't save automatically. Memory stays empty.**

---

## The Solution: Manual Memory Management (How to Achieve It)

### Option 1: Manually Pass `chat_history=` (What We Do Now)

```python
# This is what sql_node.py already does ✅

# Build message history manually
chat_history = [
    ChatMessage(role="user", content="My name is Alice"),
    ChatMessage(role="assistant", content="Nice to meet you, Alice"),
]

# Turn 2: Pass history explicitly
agent.run(
    "What's my name?",
    chat_history=chat_history  # ← Manual
)

# Agent sees previous messages:
# "Oh, Alice was mentioned earlier"
# Response: "Your name is Alice"
✅ WORKS
```

**This is the current approach. It works, just requires manual management.**

---

### Option 2: Using ChatMemoryBuffer (LlamaIndex Memory)

```python
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.storage.chat_store import SimpleChatStore

# Create memory once
chat_store = SimpleChatStore()
memory = ChatMemoryBuffer.from_defaults(
    chat_store=chat_store,
    chat_store_key="user-123",  # session ID
    token_limit=4000
)

# Turn 1
await memory.aput(ChatMessage(role="user", content="My name is Alice"))
await memory.aput(ChatMessage(role="assistant", content="Nice to meet you"))

# Turn 2
await memory.aput(ChatMessage(role="user", content="What's my name?"))

# Retrieve all messages
history = await memory.aget_all()
# [alice_message, response_message, question_message]
✅ Memory is populated

# Pass to agent
agent.run("What's my name?", chat_history=history)
✅ WORKS (but you had to manually manage put/get)
```

---

## Real Example: From Your Current Code

### Current Code (sql_node.py)

```python
# Line 33: Convert LangGraph state to LlamaIndex format
def _to_llama_chat_history(messages):
    """Convert LangGraph messages to LlamaIndex ChatMessage objects."""
    result = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "assistant"
        result.append(ChatMessage(role=MessageRole(role), content=msg["content"]))
    return result

# Line 35-36: Use it
async def run_sql_node(state):
    query = state["query"]
    messages = state["messages"]  # From LangGraph
    
    # Convert and pass explicitly
    chat_history = _to_llama_chat_history(messages)
    agent = NlpToSqlAgentDemo()
    
    response = await agent.run(
        query,
        chat_history=chat_history  # ← Manual pass
    )
    
    return {"response": response}
```

**Your code ALREADY does this!** ✅

---

## Why This Is Not a "Blocker" (It's Just Different)

### Blocker vs Caveat

**A BLOCKER** = Can't do it at all  
❌ Phase 2 durable resume → Can't be done in LlamaIndex

**A CAVEAT** = Can do it, but requires more work  
⚠️ Multi-turn memory → Can be done, just needs manual management

---

### Why This Matters

```
LangGraph:
├─ Saves automatically ✅
├─ Loads automatically ✅
└─ You do nothing ✅
   Result: Effortless multi-turn

LlamaIndex:
├─ You manually save ⚠️
├─ You manually load ⚠️
└─ You pass to agent ⚠️
   Result: Works, but you control it
```

**LlamaIndex gives you MORE control, but requires more work.**

---

## How to Implement This (Step-by-Step)

### Step 1: Store Messages (After Each Turn)

```python
# After user asks something
user_message = ChatMessage(role="user", content=user_input)
await memory.aput(user_message)  # Save user message

# After agent responds
agent_response = await agent.run(user_input, chat_history=history)
assistant_message = ChatMessage(role="assistant", content=agent_response)
await memory.aput(assistant_message)  # Save assistant message
```

### Step 2: Load Messages (Before Each Turn)

```python
# Before making agent call
chat_history = await memory.aget_all()  # Get all previous messages

# Use in agent
response = await agent.run(
    user_input,
    chat_history=chat_history  # Pass history
)
```

### Step 3: Persist (Optional — For Cross-Session Memory)

```python
# Save to JSON file
await memory.persist_to_file("session_user_123.json")

# Load from JSON file (next day, new process)
memory = await DualLayerMemory.load_from_file("session_user_123.json")
history = await memory.get_chat_history()
```

---

## Complete Working Example

```python
from llama_index.core.base.llms.types import ChatMessage, MessageRole
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.storage.chat_store import SimpleChatStore

# Setup (once)
chat_store = SimpleChatStore()
memory = ChatMemoryBuffer.from_defaults(
    chat_store=chat_store,
    chat_store_key="alice-session",
    token_limit=4000
)

# Turn 1
user_input_1 = "My name is Alice"
await memory.aput(ChatMessage(role="user", content=user_input_1))
response_1 = agent.run(user_input_1)
await memory.aput(ChatMessage(role="assistant", content=response_1))
# Memory now has: [alice_message, response]

# Turn 2
user_input_2 = "What's my name?"
chat_history = await memory.aget_all()  # Get [alice_message, response]
await memory.aput(ChatMessage(role="user", content=user_input_2))
response_2 = agent.run(user_input_2, chat_history=chat_history)
# Agent sees previous messages!
# Response: "Your name is Alice"
await memory.aput(ChatMessage(role="assistant", content=response_2))
# Memory now has: [alice_message, response, question, answer]

✅ Multi-turn works!
```

---

## Comparison: How to Achieve Multi-Turn Memory

### LangGraph (What We Currently Use)

```python
# You do nothing special ✅
response = await graph.astream(
    {"messages": [new_message]},
    config={"configurable": {"thread_id": "user-123"}}
)

# LangGraph:
# - Automatically loads previous messages ✅
# - Automatically saves new messages ✅
# - Agent sees full history ✅
```

**Effort**: None. LangGraph handles it.

---

### LlamaIndex (What You Could Use)

```python
# You manage manually ⚠️
history = await memory.aget_all()  # Step 1: Load

response = await agent.run(
    user_input,
    chat_history=history  # Step 2: Pass
)

await memory.aput(ChatMessage(...))  # Step 3: Save

# You:
# - Load previous messages ✅ (but manual)
# - Pass to agent ✅ (but manual)
# - Save new messages ✅ (but manual)
```

**Effort**: Moderate. You manage messages explicitly.

---

## Why We Say "⚠️ Manual"

It's not a blocker — you CAN do multi-turn memory in LlamaIndex.

But it requires more code:

```
LangGraph:  2 lines
  response = graph.invoke(..., config={thread_id})

LlamaIndex: 5+ lines
  history = await memory.aget_all()
  response = await agent.run(..., chat_history=history)
  await memory.aput(user_msg)
  await memory.aput(response)
  # Plus setup: create memory, init chat_store, etc.
```

**It's not broken. It's just more verbose.**

---

## In Your Project: What You're Already Doing

### Current Approach (sql_node.py)

```python
# LangGraph provides messages
state["messages"]  # From MemorySaver, already multi-turn ✅

# Convert to LlamaIndex format
chat_history = _to_llama_chat_history(state["messages"])

# Pass to agent
response = await agent.run(query, chat_history=chat_history)

# LangGraph automatically saves response back to MemorySaver
```

**This works perfectly!** ✅

You're using:
- **LangGraph** for memory management (automatic)
- **LlamaIndex** for query execution (just the logic)
- Best of both worlds

---

## Summary: Multi-Turn Memory

### What It Is
Conversation memory that remembers all previous turns, not just the current one.

### Why LlamaIndex Requires Manual Work
LlamaIndex's agent doesn't auto-save messages to memory. You must:
1. Save messages after each turn
2. Load messages before each turn
3. Pass to agent

### Why LangGraph Is Automatic
LangGraph's state management automatically:
1. Saves messages after each turn
2. Loads messages before each turn
3. Passes to graph automatically

### In Your Project
You're doing it correctly:
- LangGraph saves/loads via MemorySaver ✅
- LlamaIndex just executes queries ✅
- Multi-turn memory works perfectly ✅

### Should You Change?
**No.** Your current approach is optimal:
- ✅ Simple
- ✅ Works
- ✅ No extra code needed
- ✅ Both frameworks doing what they're best at

---

## Decision: Use Current Approach

**Current Setup (Optimal)**:
```
LangGraph MemorySaver
    ↓
(Stores multi-turn messages via thread_id)
    ↓
LlamaIndex Agent
    ↓
(Uses messages, doesn't manage them)
    ↓
✅ Clean separation of concerns
✅ Each framework does one job well
```

**Don't change to pure LlamaIndex unless you really need to.**

---

## Quick Reference

| Feature | LangGraph | LlamaIndex |
|---------|-----------|-----------|
| Auto-save messages | ✅ Yes | ❌ No |
| Auto-load messages | ✅ Yes | ❌ No |
| Pass to agent | ✅ Auto | ⚠️ Manual |
| Code complexity | Simple | More verbose |
| Recommended | ✅ **USE THIS** | ⚠️ Works if manual |

---

**Bottom Line**: Your current hybrid approach is already optimal. Don't change it. Multi-turn memory works perfectly through LangGraph's MemorySaver.
