"""
router_supervisor.py — Pattern 1: classify-and-dispatch supervisor.

Uses the router to classify the question, then dispatches to exactly one
specialist agent and returns its result in a uniform envelope. Simple, cheap and
predictable: one classification, one agent, one answer. (Pattern 2, the
agents-as-tools orchestrator, lives in orchestrator.py for questions that need
several agents to cooperate.)
"""

from customer_support.supervisor.router import route
from customer_support.agents.knowledge.agent import answer as knowledge_answer
from customer_support.agents.billing.agent import answer as billing_answer
from customer_support.agents.orders.agent import answer as orders_answer
from customer_support.agents.escalation.agent import answer as escalation_answer


def handle(question: str, customer_id: str) -> dict:
    """Route a question to one specialist and return its result.

    Args:
        question: The customer's message.
        customer_id: The authenticated customer (injected into agents that
            need it; the knowledge agent does not).

    Returns:
        {"agent": <name>, "result": <that agent's result dict>}.
    """
    agent = route(question)

    if agent == "knowledge":
        result = knowledge_answer(question)
    elif agent == "billing":
        result = billing_answer(question, customer_id)
    elif agent == "orders":
        result = orders_answer(question, customer_id)
    else:  # escalation (also the fallback)
        result = escalation_answer(question, customer_id)

    return {"agent": agent, "result": result}