"""
repository.py — data access layer for the business tables.

Centralizes how we read customers, orders and payments, so agents and tools
never write raw queries themselves. Functions open their own session and return
plain dicts (not ORM objects), so callers get stable data with no attachment to
a closed session. Read-only for now; guarded writes (refunds) will live in their
own functions when the Orders agent arrives.
"""

from customer_support.db.session import get_session
from customer_support.db.models import Customer, Payment
from customer_support.db.models import Order
from customer_support.db.models import Escalation


def _payment_to_dict(p: Payment) -> dict:
    return {
        "payment_id": str(p.id),
        "order_id": str(p.order_id),
        "amount": float(p.amount),
        "currency": p.currency,
        "status": p.status,
        "method": p.method,
        "created_at": p.created_at.isoformat(),
    }


def get_customer_by_email(email: str) -> dict | None:
    """Look up a customer by email. Returns a dict or None."""
    with get_session() as db:
        customer = db.query(Customer).filter(Customer.email == email).one_or_none()
        if customer is None:
            return None
        return {
            "customer_id": str(customer.id),
            "name": customer.name,
            "email": customer.email,
        }


def get_payments_for_customer(customer_id: str) -> list[dict]:
    """Return all payments for a customer, newest first."""
    with get_session() as db:
        payments = (
            db.query(Payment)
            .filter(Payment.customer_id == customer_id)
            .order_by(Payment.created_at.desc())
            .all()
        )
        return [_payment_to_dict(p) for p in payments]


def get_order(order_id: str) -> dict | None:
    """Look up an order by id. Returns a dict or None."""
    with get_session() as db:
        o = db.query(Order).filter(Order.id == order_id).one_or_none()
        if o is None:
            return None
        return {
            "order_id": str(o.id),
            "customer_id": str(o.customer_id),
            "total": float(o.total),
            "currency": o.currency,
            "status": o.status,
            "created_at": o.created_at.isoformat(),
        }


def get_customer_orders(customer_id: str) -> list[dict]:
    """Return the customer's orders, newest first (to resolve references)."""
    with get_session() as db:
        rows = (
            db.query(Order)
            .filter(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
            .all()
        )
        return [
            {
                "order_id": str(o.id),
                "total": float(o.total),
                "currency": o.currency,
                "status": o.status,
                "created_at": o.created_at.isoformat(),
            }
            for o in rows
        ]


def get_payment_for_order(order_id: str) -> dict | None:
    """Return the payment for an order (first one), or None."""
    with get_session() as db:
        p = (
            db.query(Payment)
            .filter(Payment.order_id == order_id)
            .first()
        )
        if p is None:
            return None
        return {
            "payment_id": str(p.id),
            "amount": float(p.amount),
            "currency": p.currency,
            "status": p.status,
        }

def list_escalations(status: str | None = None) -> list[dict]:
    with get_session() as db:
        q = db.query(Escalation)
        if status:
            q = q.filter(Escalation.status == status)
        rows = q.order_by(Escalation.created_at.desc()).all()
        return [
            {
                "escalation_id": str(e.id),
                "customer_id": str(e.customer_id),
                "question": e.question,
                "status": e.status,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ]

def list_customers() -> list[dict]:
    with get_session() as db:
        rows = db.query(Customer).order_by(Customer.created_at).all()
        return [
            {"customer_id": str(c.id), "name": c.name, "email": c.email}
            for c in rows
        ]