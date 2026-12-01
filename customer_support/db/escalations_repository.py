"""
escalations_repository.py — write operations for escalations (human hand-off).
"""

from customer_support.db.session import get_session
from customer_support.db.models import Escalation


def create_escalation(customer_id: str, question: str) -> dict:
    """Create an open escalation ticket for a human to pick up."""
    with get_session() as db:
        esc = Escalation(customer_id=customer_id, question=question, status="open")
        db.add(esc)
        db.flush()
        return {
            "escalation_id": str(esc.id),
            "customer_id": str(esc.customer_id),
            "question": esc.question,
            "status": esc.status,
        }