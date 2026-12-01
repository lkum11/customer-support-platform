"""
agent.py — the Orders agent's public interface.

Wires the Postgres checkpointer to the graph and exposes two entry points:
  - answer(): start a request; runs until the graph finishes OR pauses at the
    refund approval interrupt.
  - resume(): continue a paused graph with a human's approve/reject decision.

State is persisted by the checkpointer keyed by thread_id, so a paused refund
survives a process restart and resumes exactly where it stopped.
"""

import uuid

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from customer_support.config import CHECKPOINTER_DB_URL
from customer_support.agents.orders.graph import build_graph, SYSTEM_PROMPT


def _initial_state(question: str, customer_id: str) -> dict:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ],
        "customer_id": customer_id,
    }


def answer(question: str, customer_id: str) -> dict:
    """Start an orders request.

    Returns either a completed answer, or a pending-approval result carrying the
    thread_id needed to approve/reject and the refund details to show a human.
    """
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    with PostgresSaver.from_conn_string(CHECKPOINTER_DB_URL) as checkpointer:
        graph = build_graph(checkpointer)
        result = graph.invoke(_initial_state(question, customer_id), config=config)

    # A pause surfaces as __interrupt__ in the result.
    if "__interrupt__" in result:
        payload = result["__interrupt__"][0].value
        return {
            "status": "pending_approval",
            "thread_id": thread_id,
            "refund": payload.get("refund"),
            "answer": (
                "Your refund request has been submitted and is pending review. "
                "We'll update you as soon as it's been looked at."
            ),
        }

    return {
        "status": "completed",
        "thread_id": thread_id,
        "answer": result.get("answer"),
    }


def resume(thread_id: str, decision: str, approved_by: str) -> dict:
    """Resume a paused refund with a human decision.

    Validates that the thread exists and is actually awaiting approval before
    resuming, returning a clear error instead of crashing on an unknown or
    already-resolved thread.
    """
    config = {"configurable": {"thread_id": thread_id}}

    with PostgresSaver.from_conn_string(CHECKPOINTER_DB_URL) as checkpointer:
        graph = build_graph(checkpointer)
        # a snapshot of that thread’s state (LangGraph reads it from the checkpointer)
        state = graph.get_state(config) 

        # the thread doesn’t exist
        if not state.values: 
            return {"status": "error", "message": f"No approval thread found: {thread_id}"}

        # the graph has nothing pending to run; it already finished (resolved)
        if not state.next: 
            return {
                "status": "error",
                "message": "This refund is not awaiting approval (already resolved).",
            }

        result = graph.invoke(
            Command(resume={"decision": decision, "approved_by": approved_by}),
            config=config,
        )

    return {"status": "completed", "answer": result.get("answer")}