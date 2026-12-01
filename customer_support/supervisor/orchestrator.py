"""
orchestrator.py — Pattern 2: agents-as-tools supervisor.

The supervisor is itself an LLM running a tool loop whose tools are the
specialist teams (adapters in orchestrator_tools.py). It decides which team(s)
to consult, may consult several, and composes one friendly final answer for the
customer.

Three production concerns are handled in code, not left to the LLM:
  - identity injection: customer_id is passed into every team adapter, never
    chosen by the supervisor LLM.
  - refund pause: if the orders team returns a pending approval, the loop
    SHORT-CIRCUITS and returns that result directly, so the durable approval
    state (thread_id) is never relayed through — and possibly mangled by — an
    LLM turn.
  - depth cap: the loop is bounded, since each team call itself runs an LLM.
"""

import json

from customer_support.config import MAX_AGENT_STEPS
from customer_support.llm.client import chat
from customer_support.supervisor.orchestrator_schemas import ORCHESTRATOR_TOOLS
from customer_support.supervisor.orchestrator_tools import (
    ask_knowledge,
    ask_billing,
    ask_orders,
    escalate,
)

# All adapters share the uniform signature (question, customer_id) -> dict.
TOOL_REGISTRY = {
    "ask_knowledge": ask_knowledge,
    "ask_billing": ask_billing,
    "ask_orders": ask_orders,
    "escalate": escalate,
}

SYSTEM_PROMPT = (
    "You are a customer support supervisor. You coordinate specialist teams, "
    "which you consult using the provided tools. Work out what the customer "
    "needs, ask the appropriate team (or teams, if the request spans more than "
    "one), and then write a single clear, friendly answer for the customer. "
    "Base your answer only on what the teams return. Do not expose internal "
    "identifiers or system details. "
    "Never say an action (like a refund) has been submitted, initiated or completed "
    "unless a team's response explicitly confirms it. If a team asks for more "
    "information, relay that request to the customer; do not imply the action is done."
)


def handle(question: str, customer_id: str, history: list[dict] | None = None) -> dict:
    """Answer a customer request by orchestrating the specialist teams.

    Returns:
        Normal: {"answer": <supervisor-composed answer>}.
        Refund pause: {"answer": <friendly message>, "status":
            "pending_approval", "thread_id": ..., "agent": "orders"}.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": question})

    for _ in range(MAX_AGENT_STEPS):
        response = chat(messages, tools=ORCHESTRATOR_TOOLS)
        message = response.choices[0].message

        # No tool calls -> the supervisor has written its final answer.
        if not message.tool_calls:
            return {"answer": message.content}

        messages.append(message)

        for call in message.tool_calls:
            name = call.function.name
            args = json.loads(call.function.arguments)
            tool = TOOL_REGISTRY.get(name)

            if tool is None:
                result = {"answer": f"Unknown team: {name}"}
            else:
                # Identity is injected here; the LLM supplied only `question`.
                result = tool(question=args["question"], customer_id=customer_id)

            # SHORT-CIRCUIT: a refund pause exits the orchestrator immediately,
            # returning the durable approval state as structured data.
            if result.get("status") == "pending_approval":
                return {
                    "answer": result["answer"],
                    "status": "pending_approval",
                    "thread_id": result.get("thread_id"),
                    "agent": "orders",
                }

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": result.get("answer", ""),
                }
            )

    return {"answer": "I wasn't able to complete that request. Please try again."}