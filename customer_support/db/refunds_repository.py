"""
refunds_repository.py — write operations for the refund lifecycle.

Kept separate from the read-only repository because these move money and need
transaction-careful handling. Covers the lifecycle: create a pending refund
(idempotent), then complete or reject it on human decision.
"""

from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone
from customer_support.db.session import get_session
from customer_support.db.models import Refund


def _to_dict(r: Refund) -> dict:
    return {
        "refund_id": str(r.id),
        "payment_id": str(r.payment_id),
        "customer_id": str(r.customer_id),
        "thread_id": r.thread_id,
        "amount": float(r.amount),
        "currency": r.currency,
        "status": r.status,
        "idempotency_key": r.idempotency_key,
        "requested_by": r.requested_by,
        "approved_by": r.approved_by,
        "reason": r.reason,
        "decided_at": r.decided_at.isoformat() if r.decided_at else None,
    }


def create_pending_refund(
    payment_id, amount, currency, idempotency_key,
    requested_by, customer_id, thread_id, reason=None,
) -> dict:
    """Create a refund in 'requested' state, idempotently.

    If a refund with the same idempotency_key already exists, returns that
    existing refund instead of creating a duplicate (so calling twice is safe).
    """
    with get_session() as db:
        refund = Refund(
            payment_id=payment_id,
            customer_id=customer_id,
            thread_id=thread_id,
            amount=amount,
            currency=currency,
            status="requested",
            idempotency_key=idempotency_key,
            requested_by=requested_by,
            reason=reason,
        )
        db.add(refund)
        try:
            db.flush()  # triggers the unique constraint now
            return _to_dict(refund)
        except IntegrityError:
            db.rollback()
            existing = (
                db.query(Refund)
                .filter(Refund.idempotency_key == idempotency_key)
                .one()
            )
            return _to_dict(existing)


def complete_refund(refund_id: str, approved_by: str) -> dict:
    """Mark a refund approved and completed (the money-moving step)."""
    with get_session() as db:
        refund = db.query(Refund).filter(Refund.id == refund_id).one()
        refund.status = "completed"
        refund.approved_by = approved_by
        refund.decided_at = datetime.now(timezone.utc)
        # In a fuller system we'd also flip the payment's status to 'refunded'
        # here, in the same transaction.
        return _to_dict(refund)


def reject_refund(refund_id: str, approved_by: str) -> dict:
    """Mark a refund rejected (terminal, no money moves)."""
    with get_session() as db:
        refund = db.query(Refund).filter(Refund.id == refund_id).one()
        refund.status = "rejected"
        refund.approved_by = approved_by
        refund.decided_at = datetime.now(timezone.utc)
        return _to_dict(refund)