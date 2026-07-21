"""
Dual-layer memory for LlamaIndex workflows.

Combines:
  1. ChatMemoryBuffer + SimpleChatStore for chat history (multi-turn)
  2. Workflow Context snapshots for full state persistence (durable resume)

This mirrors LangGraph's approach: separate chat memory from workflow state.
"""

import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from llama_index.core.base.llms.types import ChatMessage, MessageRole
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.storage.chat_store import SimpleChatStore
from llama_index.core.workflow import Context

logger = logging.getLogger(__name__)


class DualLayerMemory:
    """
    Unified memory interface combining chat history + workflow state.

    Responsibilities:
      - Chat history (multi-turn): ChatMemoryBuffer + SimpleChatStore
      - Workflow state snapshots: Context.to_dict() / from_dict()
      - Serialization: both layers are JSON-safe
    """

    def __init__(self, session_id: str, token_limit: int = 4000):
        self.session_id = session_id
        self.token_limit = token_limit

        # Chat history layer (messages only)
        self.chat_store = SimpleChatStore()
        self.chat_memory = ChatMemoryBuffer.from_defaults(
            chat_store=self.chat_store,
            chat_store_key=session_id,
            token_limit=token_limit,
        )

        # Workflow state layer (full Context snapshot)
        self.context_snapshots: Dict[str, Any] = {}  # timestamp -> context dict

        logger.info(f"Initialized DualLayerMemory for session {session_id}")

    async def add_message(self, role: str, content: str) -> None:
        """Add a message to chat history."""
        msg = ChatMessage(role=MessageRole(role.lower()), content=content)
        await self.chat_memory.aput(msg)
        logger.debug(f"Added message: {role} - {content[:50]}...")

    async def get_chat_history(self) -> List[ChatMessage]:
        """Retrieve all messages in chat history."""
        return await self.chat_memory.aget_all()

    async def save_context_snapshot(self, ctx: Context, step_name: str) -> str:
        """
        Serialize current workflow Context (checkpoint) for durable resume.

        Returns the snapshot key (timestamp) for later retrieval.

        NOTE: This is proof-of-concept. Actual resume is blocked by LlamaIndex
        limitation — see llamaindex_completely/README.md for details.
        """
        from llama_index.core.workflow import JsonSerializer

        snapshot_key = datetime.now().isoformat()
        try:
            snapshot = ctx.to_dict(serializer=JsonSerializer())
            self.context_snapshots[snapshot_key] = {
                "step": step_name,
                "context": snapshot,
                "timestamp": snapshot_key,
            }
            logger.info(f"Saved Context snapshot at step '{step_name}' (key: {snapshot_key})")
            return snapshot_key
        except Exception as e:
            logger.warning(f"Failed to save Context snapshot: {e}")
            return None

    def get_context_snapshot(self, key: str) -> Optional[Dict[str, Any]]:
        """Retrieve a previously saved Context snapshot."""
        if key in self.context_snapshots:
            return self.context_snapshots[key]["context"]
        logger.warning(f"Snapshot key '{key}' not found")
        return None

    def list_snapshots(self) -> List[Dict[str, str]]:
        """List all saved snapshots (for debugging / recovery UI)."""
        return [
            {"key": k, "step": v["step"], "timestamp": v["timestamp"]}
            for k, v in self.context_snapshots.items()
        ]

    def to_dict(self) -> Dict[str, Any]:
        """Serialize entire memory to JSON-safe dict."""
        chat_history = self.chat_store.to_dict()  # SimpleChatStore is JSON-serializable
        return {
            "session_id": self.session_id,
            "token_limit": self.token_limit,
            "chat_store": chat_history,
            "context_snapshots": self.context_snapshots,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DualLayerMemory":
        """Deserialize memory from JSON dict."""
        memory = cls(
            session_id=data["session_id"],
            token_limit=data.get("token_limit", 4000),
        )
        # Restore chat store
        memory.chat_store = SimpleChatStore.from_dict(data.get("chat_store", {}))
        memory.chat_memory = ChatMemoryBuffer.from_defaults(
            chat_store=memory.chat_store,
            chat_store_key=data["session_id"],
            token_limit=data.get("token_limit", 4000),
        )
        # Restore context snapshots
        memory.context_snapshots = data.get("context_snapshots", {})
        logger.info(f"Restored DualLayerMemory for session {data['session_id']}")
        return memory

    async def persist_to_file(self, filepath: str) -> None:
        """Save memory to JSON file."""
        data = self.to_dict()
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Persisted memory to {filepath}")

    @classmethod
    async def load_from_file(cls, filepath: str) -> "DualLayerMemory":
        """Load memory from JSON file."""
        with open(filepath, "r") as f:
            data = json.load(f)
        logger.info(f"Loaded memory from {filepath}")
        return cls.from_dict(data)
