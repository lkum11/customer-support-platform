"""
orchestrator_tools.py — specialist agents wrapped as tools for the orchestrator.

In the agents-as-tools pattern the supervisor LLM calls these to delegate to a
specialist. Each returns that agent's full result dict; the orchestrator loop
decides what to do with it (feed the answer back to the supervisor LLM, or, for
a refund pause, short-circuit). customer_id is injected by the orchestrator, not
supplied by the supervisor LLM, so identity is never model-controlled.
"""

from customer_support.agents.knowledge.agent import answer as knowledge_answer
from customer_support.agents.billing.agent import answer as billing_answer
from customer_support.agents.orders.agent import answer as orders_answer
from customer_support.agents.escalation.agent import answer as escalation_answer


def ask_knowledge(question: str, customer_id: str) -> dict:
    """Delegate a product/manual question to the Knowledge agent."""
    # knowledge doesn't need identity; adapter absorbs the difference
    return knowledge_answer(question)


def ask_billing(question: str, customer_id: str) -> dict:
    """Delegate a billing/payments question to the Billing agent."""
    return billing_answer(question, customer_id)


def ask_orders(question: str, customer_id: str) -> dict:
    """Delegate an order/refund question to the Orders agent.

    May return a pending-approval result (refund awaiting a human); the
    orchestrator short-circuits on that rather than feeding it back to the LLM.
    """
    return orders_answer(question, customer_id)


def escalate(question: str, customer_id: str) -> dict:
    """Hand the issue to a human via the Escalation agent."""
    return escalation_answer(question, customer_id)