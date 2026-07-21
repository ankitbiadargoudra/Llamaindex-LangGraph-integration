"""
Event types for the pure LlamaIndex orchestration workflow.

Each branch (RAG, SQL, Other) is emitted as a distinct event type from the classifier step.
These events are automatically routed to matching handler steps via type union returns.
"""

from llama_index.core.workflow import Event


class RagBranch(Event):
    """Emitted when classifier routes to static RAG (document retrieval)."""
    query: str
    reasoning: str = ""


class SqlBranch(Event):
    """Emitted when classifier routes to NL-to-SQL (live device data)."""
    query: str
    reasoning: str = ""


class OtherBranch(Event):
    """Emitted when classifier can't match RAG or SQL patterns."""
    query: str
    reasoning: str = ""


class ConfirmationRequired(Event):
    """Emitted when an action requires human approval (Phase 2)."""
    action_description: str
    action_id: str = ""
    payload: dict = None


class UserApproved(Event):
    """Emitted when human approves an action."""
    action_id: str
    approval_comment: str = ""


class UserRejected(Event):
    """Emitted when human rejects an action."""
    action_id: str
    rejection_reason: str = ""
