"""
graph.py — the Orders agent as a LangGraph state graph.

The whole agent is a graph so a refund can PAUSE for human approval and resume
later (even after a restart), with state persisted by a checkpointer. Reads
(get_order) run inline; a refund (issue_refund) detours through request_refund
-> interrupt (pause) -> execute_refund.

This module defines the state, nodes and wiring. The checkpointer and the
public answer()/resume() functions live in agent.py.
"""

import json
from typing import TypedDict, Optional

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from customer_support.llm.client import chat
from customer_support.agents.rbac import check_permission, PermissionDenied
from customer_support.agents.orders.schemas import ORDERS_TOOLS
from customer_support.db.repository import get_order, get_payment_for_order, get_customer_orders
from customer_support.db.refunds_repository import (
    create_pending_refund,
    complete_refund,
    reject_refund,
)

AGENT_NAME = "orders"

SYSTEM_PROMPT = (
    "You are an orders support assistant. Use get_customer_orders to look up "
    "the customer's orders when they refer to one indirectly (e.g. 'my last "
    "order'). Use get_order for a specific order id. Use issue_refund only when "
    "the customer is owed a refund; it requires human approval before taking "
    "effect. If the order they mean is ambiguous (more than one could match), "
    "ask them which one rather than guessing. Only act on the current "
    "customer's orders."
)


class OrdersState(TypedDict, total=False):
    messages: list[dict]          # OpenAI-format conversation
    customer_id: str              # injected identity
    pending_tool: Optional[dict]  # the tool call being handled {id, name, args}
    pending_refund: Optional[dict]
    decision: Optional[str]       # "approved" / "rejected" (set on resume)
    approved_by: Optional[str]
    answer: Optional[str]


def agent_node(state: OrdersState) -> dict:
    messages = state["messages"]
    response = chat(messages, tools=ORDERS_TOOLS)
    message = response.choices[0].message

    # Store as a plain dict so the checkpointer can serialize the state.
    assistant_msg = {"role": "assistant", "content": message.content}
    if message.tool_calls:
        assistant_msg["tool_calls"] = [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            }
            for tc in message.tool_calls
        ]
    messages.append(assistant_msg)

    if not message.tool_calls:
        return {"messages": messages, "answer": message.content, "pending_tool": None}

    call = message.tool_calls[0]
    pending_tool = {
        "id": call.id,
        "name": call.function.name,
        "args": json.loads(call.function.arguments),
    }
    return {"messages": messages, "pending_tool": pending_tool}

def get_customer_orders_node(state: OrdersState) -> dict:
    """List the customer's orders inline (scoped to them)."""
    try:
        check_permission(AGENT_NAME, "get_customer_orders")
    except PermissionDenied as e:
        messages = _append_tool_result(state, f"Permission denied: {e}")
        return {"messages": messages, "pending_tool": None}

    orders = get_customer_orders(state["customer_id"])
    result = json.dumps(orders) if orders else "This customer has no orders."
    messages = _append_tool_result(state, result)
    return {"messages": messages, "pending_tool": None}


def route_after_agent(state: OrdersState) -> str:
    """Decide where to go based on what the LLM asked for."""
    pending = state.get("pending_tool")
    if not pending:
        return END
    if pending["name"] == "get_order":
        return "get_order"
    if pending["name"] == "issue_refund":
        return "request_refund"
    if pending["name"] == "get_customer_orders":
        return "get_customer_orders"
    return END


def _append_tool_result(state: OrdersState, content: str) -> list[dict]:
    """Append a tool-result message for the current tool call."""
    messages = state["messages"]
    messages.append(
        {
            "role": "tool",
            "tool_call_id": state["pending_tool"]["id"],
            "content": content,
        }
    )
    return messages


def get_order_node(state: OrdersState) -> dict:
    """Read an order inline (no approval needed), scoped to the customer."""
    try:
        check_permission(AGENT_NAME, "get_order")
    except PermissionDenied as e:
        messages = _append_tool_result(state, f"Permission denied: {e}")
        return {"messages": messages, "pending_tool": None}
    args = state["pending_tool"]["args"]
    order = get_order(args["order_id"])

    if order is None or order["customer_id"] != state["customer_id"]:
        result = "Order not found for this customer."
    else:
        result = json.dumps(order)

    messages = _append_tool_result(state, result)
    return {"messages": messages, "pending_tool": None}


def request_refund_node(state: OrdersState, config) -> dict:
    """Create a pending refund, then pause for human approval (interrupt)."""
    args = state["pending_tool"]["args"]
    customer_id = state["customer_id"]
    thread_id = config["configurable"]["thread_id"]

    # RBAC: only the orders agent may request a refund.
    try:
        check_permission(AGENT_NAME, "issue_refund")
    except PermissionDenied as e:
        messages = _append_tool_result(state, f"Permission denied: {e}")
        return {"messages": messages, "pending_tool": None}

    # Verify the order belongs to this customer and find its payment.
    order = get_order(args["order_id"])
    if order is None or order["customer_id"] != customer_id:
        messages = _append_tool_result(state, "Order not found for this customer.")
        return {"messages": messages, "pending_tool": None}

    payment = get_payment_for_order(args["order_id"])
    if payment is None:
        messages = _append_tool_result(state, "No payment found for this order.")
        return {"messages": messages, "pending_tool": None}

    # Deterministic idempotency key: the same logical refund yields the same key.
    idem_key = f"{customer_id}:{args['order_id']}:{args['amount']}"
    refund = create_pending_refund(
        payment_id=payment["payment_id"],
        amount=args["amount"],
        currency=payment["currency"],
        idempotency_key=idem_key,
        requested_by=AGENT_NAME,
        customer_id=customer_id,
        thread_id=thread_id,
        reason=args.get("reason"),
    )

    # PAUSE: state is checkpointed to Postgres; resumes with the human decision.
    decision_data = interrupt(
        {"prompt": "Approve this refund?", "refund": refund}
    )

    return {
        "pending_refund": refund,
        "decision": decision_data["decision"],
        "approved_by": decision_data["approved_by"],
    }


def execute_refund_node(state: OrdersState) -> dict:
    """Apply the human decision: complete or reject the refund."""
    refund = state["pending_refund"]
    if state["decision"] == "approved":
        result = complete_refund(refund["refund_id"], state["approved_by"])
        summary = f"Refund {result['status']}: {result['amount']} {result['currency']}."
    else:
        result = reject_refund(refund["refund_id"], state["approved_by"])
        summary = f"Refund {result['status']}."

    messages = _append_tool_result(state, summary)
    return {"messages": messages, "pending_tool": None}


def build_graph(checkpointer):
    """Wire the nodes into a graph and compile it with the given checkpointer."""
    builder = StateGraph(OrdersState)

    builder.add_node("agent", agent_node)
    builder.add_node("get_order", get_order_node)
    builder.add_node("request_refund", request_refund_node)
    builder.add_node("execute_refund", execute_refund_node)
    builder.add_node("get_customer_orders", get_customer_orders_node)

    builder.add_edge(START, "agent")
    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "get_order": "get_order",
            "get_customer_orders": "get_customer_orders",
            "request_refund": "request_refund", 
            END: END
        },
    )
    builder.add_edge("get_order", "agent")       # loop back to answer
    builder.add_edge("get_customer_orders", "agent")
    builder.add_edge("request_refund", "execute_refund")
    builder.add_edge("execute_refund", "agent")  # loop back to respond

    return builder.compile(checkpointer=checkpointer)