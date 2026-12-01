"""
rbac.py — per-agent tool permissions (app-level RBAC).

Each specialist agent is scoped to the tools it is allowed to use. The agent
loop checks permission before executing any tool call, so an agent can never
run a tool outside its scope — the boundary is enforced by code, not by trusting
the LLM. This is the single chokepoint the audit log will later hook into.
"""


class PermissionDenied(Exception):
    """Raised when an agent attempts a tool it is not permitted to use."""


# Agent name -> set of tool names it may call. Least privilege: an agent gets
# only what its job needs. The Billing agent is read-only (no write tools).
AGENT_PERMISSIONS: dict[str, set[str]] = {
    "knowledge": {"search_manual"},
    "billing": {"get_payments"},
    "orders": {"get_order", "get_customer_orders", "issue_refund"},
}


def check_permission(agent_name: str, tool_name: str) -> None:
    """Raise PermissionDenied if agent_name may not use tool_name.

    Args:
        agent_name: The calling agent (e.g. "billing").
        tool_name: The tool the LLM asked to run (e.g. "get_payments").

    Raises:
        PermissionDenied: when the tool is outside the agent's allowed set.
    """
    allowed = AGENT_PERMISSIONS.get(agent_name, set())
    if tool_name not in allowed:
        raise PermissionDenied(
            f"Agent '{agent_name}' is not permitted to use tool '{tool_name}'."
        )