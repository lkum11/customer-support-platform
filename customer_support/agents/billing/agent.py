"""
agent.py — the Billing agent (read-only).

Answers a customer's billing questions from their payment records. Loop
mechanics (RBAC, identity injection, the tool loop) live in agents.base; this
module supplies only the billing specifics. customer_id is injected from the
authenticated request, never chosen by the LLM.
"""

from customer_support.agents.base import run_agent
from customer_support.agents.billing.schemas import BILLING_TOOLS
from customer_support.agents.billing.tools import get_payments

AGENT_NAME = "billing"

TOOL_REGISTRY = {
    "get_payments": get_payments,
}

SYSTEM_PROMPT = (
    "You are a billing support assistant. Answer the customer's billing "
    "questions using ONLY the get_payments tool. Do not guess amounts, "
    "statuses or dates. If the data does not answer the question, say so. "
    "You can read payment information but cannot make any changes, refunds "
    "or charges."
)


def answer(question: str, customer_id: str) -> dict:
    """Answer a billing question for an authenticated customer."""
    return run_agent(
        agent_name=AGENT_NAME,
        system_prompt=SYSTEM_PROMPT,
        tools=BILLING_TOOLS,
        tool_registry=TOOL_REGISTRY,
        question=question,
        injected_args={"customer_id": customer_id},
    )