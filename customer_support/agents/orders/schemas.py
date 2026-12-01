"""
schemas.py — tool schemas for the Orders agent.

Two tools: get_order (read) and issue_refund (a guarded write that runs behind
the human-approval gate). As with billing, identity (customer_id) is injected
by the agent and is NOT exposed to the LLM here.
"""

GET_ORDER_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_order",
        "description": (
            "Look up the status and details of one of the customer's orders "
            "by its order id. Use this to answer questions about an order."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The order id to look up.",
                }
            },
            "required": ["order_id"],
        },
    },
}

ISSUE_REFUND_SCHEMA = {
    "type": "function",
    "function": {
        "name": "issue_refund",
        "description": (
            "Request a refund for a payment on one of the customer's orders. "
            "This is a sensitive action that requires human approval before it "
            "takes effect. Provide the order id, the amount, and a short reason."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The order id the refund is for.",
                },
                "amount": {
                    "type": "number",
                    "description": "The amount to refund.",
                },
                "reason": {
                    "type": "string",
                    "description": "Short reason for the refund.",
                },
            },
            "required": ["order_id", "amount", "reason"],
        },
    },
}

GET_CUSTOMER_ORDERS_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_customer_orders",
        "description": (
            "List the current customer's orders, newest first. Use this to "
            "resolve references like 'my last order' or 'my recent order', or "
            "to find which order a refund applies to."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}

ORDERS_TOOLS = [GET_ORDER_SCHEMA, GET_CUSTOMER_ORDERS_SCHEMA, ISSUE_REFUND_SCHEMA]