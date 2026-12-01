"""
orders_repository.py — write operations for orders.

Note: order+payment creation stands in for the e-commerce/checkout system that
would normally create orders. The support platform reads and refunds them; this
is a test helper so the demo can run a self-contained place-order → refund cycle.
"""

from decimal import Decimal

from customer_support.db.session import get_session
from customer_support.db.models import Order, Payment


def create_order_with_payment(
    customer_id: str, total: float, currency: str = "AED", method: str = "card"
) -> dict:
    """Create an order and its completed payment. Returns the order + payment ids."""
    with get_session() as db:
        order = Order(
            customer_id=customer_id,
            total=Decimal(str(total)),
            currency=currency,
            status="placed",
        )
        db.add(order)
        db.flush()

        payment = Payment(
            customer_id=customer_id,
            order_id=order.id,
            amount=Decimal(str(total)),
            currency=currency,
            status="completed",
            method=method,
        )
        db.add(payment)
        db.flush()

        return {
            "order_id": str(order.id),
            "payment_id": str(payment.id),
            "total": float(order.total),
            "currency": currency,
            "status": order.status,
        }