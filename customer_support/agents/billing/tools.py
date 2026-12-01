"""
tools.py — tools for the Billing agent (read-only).

The billing tools read payment data for the CURRENT customer. The customer_id
is bound by the agent from the authenticated request context, never chosen by
the LLM — so the model cannot be steered into reading another customer's data.
The LLM only decides to call the tool (and optionally filters by status).
"""

from customer_support.db.repository import get_payments_for_customer


def get_payments(customer_id: str, status: str | None = None) -> str:
    """Return the current customer's payments as readable text.

    Args:
        customer_id: The authenticated customer's id (injected by the agent,
            not provided by the LLM).
        status: Optional filter, e.g. "completed", "pending", "failed",
            "refunded".

    Returns:
        A formatted list of the customer's payments, or a message when there
        are none.
    """
    payments = get_payments_for_customer(customer_id)
    if status:
        payments = [p for p in payments if p["status"] == status]

    if not payments:
        return "No payments found for this customer."

    lines = []
    for p in payments:
        lines.append(
            f"- {p['amount']} {p['currency']} | {p['status']} | {p['method']} "
            f"| order {p['order_id']} | {p['created_at']}"
        )
    return "\n".join(lines)