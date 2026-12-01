"""
orchestrator_schemas.py — tool schemas for the orchestrator (agents-as-tools).

These describe the specialist teams to the supervisor LLM. The LLM decides which
team(s) to ask and what to ask them; it supplies only `question`. Identity
(customer_id) is injected by the orchestrator and is deliberately NOT in these
schemas, so the model can never choose whose data to access.
"""


def _team_schema(name: str, description: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "The question to ask this team, in full.",
                    }
                },
                "required": ["question"],
            },
        },
    }


ORCHESTRATOR_TOOLS = [
    _team_schema(
        "ask_knowledge",
        "Ask the product knowledge team about setup, usage, cleaning or "
        "troubleshooting (answered from the product manual).",
    ),
    _team_schema(
        "ask_billing",
        "Ask the billing team about the customer's payments, charges, amounts "
        "or payment status.",
    ),
    _team_schema(
        "ask_orders",
        "Ask the orders team about an order's status, or to request a refund "
        "for an order. Refunds require human approval.",
    ),
    _team_schema(
        "escalate",
        "Hand the issue to a human support agent for anything the other teams "
        "cannot resolve, or when the customer needs a person.",
    ),
]