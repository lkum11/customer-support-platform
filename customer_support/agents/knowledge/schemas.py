"""
schemas.py — tool schemas for the Knowledge agent.

These describe the agent's tools to the LLM in OpenAI function-calling format.
The schema is what the model reads to decide WHICH tool to call and with WHAT
arguments; the actual execution lives in tools.py. Keeping the description and
the implementation separate mirrors how the model and our code see a tool
differently.
"""

SEARCH_MANUAL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_manual",
        "description": (
            "Search the product manual for information needed to answer the "
            "customer's question. Use this for any question about the product "
            "(setup, usage, cleaning, troubleshooting, specifications). Returns "
            "relevant passages with their source and page for citation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A focused search query describing what to look for, "
                        "e.g. 'how to froth milk' or 'coffee not hot enough'."
                    ),
                }
            },
            "required": ["query"],
        },
    },
}

# All tools this agent exposes to the LLM, in one list to pass as `tools`.
KNOWLEDGE_TOOLS = [SEARCH_MANUAL_SCHEMA]