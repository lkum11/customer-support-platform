"""
base.py — the shared agent loop.

Every specialist agent runs the same tool-calling loop: call the LLM, and while
it asks for tools, enforce RBAC, execute each tool (merging in any system-injected
identity args), feed the results back, and repeat until the LLM answers or the
step budget is exhausted. Agents supply only what differs — their name, system
prompt, tool schemas, tool registry, and any injected args.
"""

import json

from customer_support.config import MAX_AGENT_STEPS
from customer_support.llm.client import chat
from customer_support.agents.rbac import check_permission, PermissionDenied


def _run_tool_calls(
    tool_calls,
    agent_name: str,
    tool_registry: dict,
    injected_args: dict,
) -> tuple[list[dict], list[str]]:
    """Execute each requested tool call under RBAC, injecting system args.

    Returns (tool-result messages to append to history, contexts).
    """
    messages = []
    contexts = []
    for call in tool_calls:
        name = call.function.name
        args = json.loads(call.function.arguments)

        try:
            check_permission(agent_name, name)
            func = tool_registry[name]
            # System-injected args (e.g. customer_id) override anything the LLM
            # supplied, so identity can never be chosen by the model.
            result = func(**{**args, **injected_args})
        except PermissionDenied as e:
            result = f"Permission denied: {e}"
        except KeyError:
            result = f"Unknown tool: {name}"

        messages.append(
            {"role": "tool", "tool_call_id": call.id, "content": result}
        )
        contexts.append(result)
    return messages, contexts


def run_agent(
    agent_name: str,
    system_prompt: str,
    tools: list[dict],
    tool_registry: dict,
    question: str,
    injected_args: dict | None = None,
) -> dict:
    """Run the tool-calling loop for one agent and return its answer.

    Args:
        agent_name: Name used for RBAC checks (e.g. "billing").
        system_prompt: The agent's system instructions.
        tools: Tool schemas exposed to the LLM.
        tool_registry: Maps tool name -> callable.
        question: The user's question.
        injected_args: System-supplied args merged into every tool call
            (e.g. {"customer_id": ...}); None for agents that inject nothing.

    Returns:
        {"answer": str, "contexts": list[str]}.
    """
    injected_args = injected_args or {}

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    contexts: list[str] = []

    for _ in range(MAX_AGENT_STEPS):
        response = chat(messages, tools=tools)
        message = response.choices[0].message

        if not message.tool_calls:
            return {"answer": message.content, "contexts": contexts}

        messages.append(message)
        tool_messages, new_contexts = _run_tool_calls(
            message.tool_calls, agent_name, tool_registry, injected_args
        )
        messages.extend(tool_messages)
        contexts.extend(new_contexts)

    return {
        "answer": "I couldn't complete the request within the allowed steps.",
        "contexts": contexts,
    }