"""
agent.py — the Escalation agent (human hand-off).

The simplest specialist: when no other agent can help, or the customer needs a
human, this creates an open escalation ticket and returns a hand-off message.
It does NOT use an LLM — the supervisor already decided to escalate, so this is
a deterministic "record the ticket and tell the customer" step. Unlike the
refund gate, there is nothing for the AI to resume; a human takes over from here.
"""

from customer_support.db.escalations_repository import create_escalation

AGENT_NAME = "escalation"


def answer(question: str, customer_id: str) -> dict:
    """Create an escalation ticket and return a hand-off message.

    Args:
        question: The customer's question/issue.
        customer_id: The authenticated customer.

    Returns:
        {"answer": str, "escalation_id": str} — the message to the customer and
        the created ticket id.
    """
    ticket = create_escalation(customer_id=customer_id, question=question)
    message = (
        "I've passed this on to our support team and created a ticket for you "
        f"(reference {ticket['escalation_id']}). A member of our team will "
        "follow up with you shortly."
    )
    return {"answer": message, "escalation_id": ticket["escalation_id"]}