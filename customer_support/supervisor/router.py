"""
router.py — intent classification for the supervisor.

Decides which specialist agent should handle a question, using the LLM with a
structured (function-calling) output so the result is always one of the known
routes. Kept separate from dispatch so routing decisions can be tested and
evaluated on their own, without invoking any agent.
"""

import json

from customer_support.llm.client import chat

# The routes the supervisor can dispatch to. Escalation doubles as the fallback
# for anything out of scope or ambiguous.
ROUTES = ["knowledge", "billing", "orders", "escalation"]

ROUTER_SYSTEM_PROMPT = (
    "You are a router for a customer support system. Classify the customer's "
    "message and choose exactly one team to handle it:\n"
    "- knowledge: product how-to, setup, usage, cleaning, troubleshooting "
    "(answered from the product manual).\n"
    "- billing: questions about payments, charges, amounts, or the status of "
    "existing payments.\n"
    "- orders: order status, or requesting a refund for an order.\n"
    "- escalation: anything else, complaints, or when a human is needed.\n"
    "Call the route function with your choice."
)

ROUTE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "route",
        "description": "Route the customer's message to the correct team.",
        "parameters": {
            "type": "object",
            "properties": {
                "agent": {
                    "type": "string",
                    "enum": ROUTES,
                    "description": "The team that should handle the message.",
                }
            },
            "required": ["agent"],
        },
    },
}


def route(question: str) -> str:
    """Classify a question and return the chosen agent name.

    Falls back to 'escalation' if the model fails to return a valid route.
    """
    messages = [
        {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    response = chat(
        messages,
        tools=[ROUTE_SCHEMA],
        tool_choice={"type": "function", "function": {"name": "route"}},
    )
    message = response.choices[0].message

    if not message.tool_calls:
        return "escalation"

    args = json.loads(message.tool_calls[0].function.arguments)
    agent = args.get("agent")
    return agent if agent in ROUTES else "escalation"