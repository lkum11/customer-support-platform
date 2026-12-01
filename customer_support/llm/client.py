"""
client.py — provider-agnostic LLM gateway.

Thin wrapper around LiteLLM so the rest of the app never calls a provider SDK
directly. Every agent sends messages through chat(); the model name, timeout
and (later) retries/fallback and the Azure swap all live here, in one place.
"""

import litellm

from customer_support.config import LLM_MODEL, OPENAI_API_KEY

# Fail fast with a clear message if the key is missing, rather than a cryptic
# error deep inside a provider call.
if not OPENAI_API_KEY:
    raise RuntimeError(
        "OPENAI_API_KEY is not set. Add it to your .env file at the repo root."
    )

TIMEOUT_SECONDS = 30


def chat(messages: list[dict], tools: list[dict] | None = None, tool_choice=None):
    """Send a conversation to the LLM and return the raw response.

    Args:
        messages: Chat messages, e.g.
            [{"role": "system", "content": ...},
             {"role": "user", "content": ...}].
        tools: Optional tool definitions (OpenAI function-calling schema). When
            provided, the model may respond by asking to call a tool instead of
            answering directly.

    Returns:
        The LiteLLM response object (OpenAI-compatible). The caller inspects
        response.choices[0].message for either content or tool_calls.
    """
    return litellm.completion(
        model=LLM_MODEL,
        messages=messages,
        tools=tools,
        tool_choice=tool_choice,
        api_key=OPENAI_API_KEY,
        timeout=TIMEOUT_SECONDS,
    )