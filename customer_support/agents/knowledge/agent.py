"""
agent.py — the Knowledge agent.

Answers product questions grounded in the manual, with citations and refusal.
All loop mechanics live in agents.base; this module supplies only what is
specific to the Knowledge agent.
"""

from customer_support.agents.base import run_agent
from customer_support.agents.knowledge.schemas import KNOWLEDGE_TOOLS
from customer_support.agents.knowledge.tools import search_manual

AGENT_NAME = "knowledge"

TOOL_REGISTRY = {
    "search_manual": search_manual,
}

SYSTEM_PROMPT = (
    "You are a customer support assistant for a coffee machine. "
    "Answer ONLY using information returned by the search_manual tool. "
    "Always search before answering a product question. "
    "Cite the source and page for every fact you state, e.g. "
    "(coffee_machine_manual.pdf, page 8). "
    "If the manual does not contain the answer, say you don't have that "
    "information in the manual rather than guessing. "
    "Do not use outside knowledge."
)


def answer(question: str) -> dict:
    """Answer a product question, grounded in the manual with citations."""
    return run_agent(
        agent_name=AGENT_NAME,
        system_prompt=SYSTEM_PROMPT,
        tools=KNOWLEDGE_TOOLS,
        tool_registry=TOOL_REGISTRY,
        question=question,
    )