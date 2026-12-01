"""
conversations_repository.py — persistence for chat conversations.

Stores the user/assistant turn history per conversation. Ownership is enforced
on load: a conversation can only be read by the customer it belongs to.
"""

from customer_support.db.session import get_session
from customer_support.db.models import Conversation
from datetime import datetime, timezone, timedelta


class ConversationNotFound(Exception):
    """Raised when a conversation doesn't exist or isn't the caller's."""


def create_conversation(customer_id: str) -> str:
    """Create a new, empty conversation. Returns its id."""
    with get_session() as db:
        conv = Conversation(customer_id=customer_id, messages=[])
        db.add(conv)
        db.flush()
        return str(conv.id)


def load_messages(conversation_id: str, customer_id: str) -> list[dict]:
    """Return a conversation's messages, enforcing ownership.

    Raises ConversationNotFound if it doesn't exist or belongs to someone else.
    """
    with get_session() as db:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id)
            .one_or_none()
        )
        if conv is None or str(conv.customer_id) != customer_id:
            raise ConversationNotFound(conversation_id)
        return conv.messages


def save_messages(conversation_id: str, messages: list[dict]) -> None:
    """Overwrite a conversation's messages and bump last activity."""
    from datetime import datetime, timezone

    with get_session() as db:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id).one()
        conv.messages = messages
        conv.last_activity_at = datetime.now(timezone.utc)


def delete_stale_conversations(inactive_hours: int = 24) -> int:
    """Delete conversations with no activity in the last inactive_hours. Returns count."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=inactive_hours)
    with get_session() as db:
        deleted = (
            db.query(Conversation)
            .filter(Conversation.last_activity_at < cutoff)
            .delete()
        )
        return deleted