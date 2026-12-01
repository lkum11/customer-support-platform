"""
schemas.py — tool schemas for the Billing agent.

Describes the billing tools to the LLM. Note the schema deliberately exposes
ONLY `status` to the model — not customer_id. Identity is injected by the agent
from the authenticated request, so the LLM cannot choose whose payments to read.
"""

GET_PAYMENTS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_payments",
        "description": (
            "Get the current customer's payment history. Use this to answer "
            "questions about charges, payment status, refunds, or amounts paid. "
            "Optionally filter by payment status."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "description": (
                        "Optional filter by payment status: 'completed', "
                        "'pending', 'failed', or 'refunded'."
                    ),
                    "enum": ["completed", "pending", "failed", "refunded"],
                }
            },
            "required": [],
        },
    },
}

BILLING_TOOLS = [GET_PAYMENTS_SCHEMA]