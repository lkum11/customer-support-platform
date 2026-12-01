"""
conversation.py — conversation memory wrapper around the orchestrator.

Loads prior turns, runs the orchestrator with that history, then saves the new
user+assistant turns (capped to the last 5 turns). Ownership is enforced on load.
"""

from customer_support.supervisor.orchestrator import handle as orchestrator_handle
from customer_support.db.conversations_repository import (
    create_conversation,
    load_messages,
    save_messages,
)

MAX_TURNS = 5  # TODO: context-window limiting / summarization when scaled


def chat(question: str, customer_id: str, conversation_id: str | None = None) -> dict:
    """Run one turn with memory. Creates a conversation if none is given."""
    if conversation_id:
        history = load_messages(conversation_id, customer_id)  # ownership enforced
    else:
        conversation_id = create_conversation(customer_id)
        history = []

    result = orchestrator_handle(question, customer_id, history)
    answer = result.get("answer", "")

    # Store only user + assistant turns; keep the last MAX_TURNS exchanges.
    new_history = history + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ]
    new_history = new_history[-(MAX_TURNS * 2):]
    save_messages(conversation_id, new_history)

    result["conversation_id"] = conversation_id
    return result