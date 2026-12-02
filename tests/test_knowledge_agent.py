"""
Unit tests for the Knowledge agent, fully offline.

Only the outer edges are faked: the LLM (``agents.base.chat``) and the vector
search backends (``rag.retrieve._embedder`` / ``_client``). The real agent loop,
``search_manual`` formatting, threshold filtering and ``search()`` payload
mapping all run for real.
"""

import json
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

# Must be set before app imports: llm/client.py raises at import without a key,
# and litellm would otherwise fetch its model-cost map over the network.
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

# retrieve.py builds the embedder (model load/download) and the Qdrant client
# at import time; stub both constructors so importing is side-effect free.
with patch("fastembed.TextEmbedding"), patch("qdrant_client.QdrantClient"):
    from customer_support.rag import retrieve

from customer_support.agents.knowledge import agent as knowledge_agent
from customer_support.agents.knowledge.schemas import KNOWLEDGE_TOOLS
from customer_support.config import COLLECTION_NAME

SOURCE = "coffee_machine_manual.pdf"
NO_INFO = "No relevant information found in the manual for this query."


# --- LLM fakes --------------------------------------------------------------

def _response(content=None, tool_calls=None):
    """Build a LiteLLM/OpenAI-shaped completion response."""
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_call_response(query, call_id="call_1"):
    call = SimpleNamespace(
        id=call_id,
        type="function",
        function=SimpleNamespace(
            name="search_manual", arguments=json.dumps({"query": query})
        ),
    )
    return _response(tool_calls=[call])


def final_response(text):
    return _response(content=text)


@pytest.fixture
def scripted_llm(monkeypatch):
    """Patch the agent loop's chat() to return queued responses.

    Returns a function: script(*responses) -> list of recorded calls, each
    {"messages": [...], "tools": [...]}. Messages are copied per call because
    run_agent keeps mutating the same list.
    """
    calls = []

    def script(*responses):
        queue = list(responses)

        def fake_chat(messages, tools=None, tool_choice=None):
            calls.append({"messages": list(messages), "tools": tools})
            return queue.pop(0)

        monkeypatch.setattr("customer_support.agents.base.chat", fake_chat)
        return calls

    return script


# --- Qdrant / embedder fakes ------------------------------------------------

class _Vector:
    def tolist(self):
        return [0.0] * 384


@pytest.fixture
def fake_qdrant(monkeypatch):
    """Replace the embedder and Qdrant client with fakes returning given hits.

    Call with a list of (text, page, score); returns the client mock so tests
    can assert on query_points().
    """

    def install(hits):
        embedder = MagicMock()
        embedder.embed.side_effect = lambda texts: iter([_Vector() for _ in texts])

        points = [
            SimpleNamespace(
                payload={
                    "text": text,
                    "page": page,
                    "source": SOURCE,
                    "section": "Section",
                },
                score=score,
            )
            for text, page, score in hits
        ]
        client = MagicMock()
        client.query_points.return_value = SimpleNamespace(points=points)

        monkeypatch.setattr(retrieve, "_embedder", embedder)
        monkeypatch.setattr(retrieve, "_client", client)
        return client

    return install


def _tool_messages(messages):
    return [m for m in messages if isinstance(m, dict) and m.get("role") == "tool"]


# --- Tests ------------------------------------------------------------------

def test_grounded_answer_includes_citations(scripted_llm, fake_qdrant):
    client = fake_qdrant(
        [
            ("Position the froth nozzle just under the surface of the milk.", 8, 0.82),
            ("Wipe the steam wand after each use.", 9, 0.71),
            ("Descaling indicator table.", 15, 0.30),  # below threshold
        ]
    )
    answer_text = (
        "Hold the froth nozzle just under the milk surface "
        f"({SOURCE}, page 8)."
    )
    calls = scripted_llm(
        tool_call_response("how to froth milk"),
        final_response(answer_text),
    )

    result = knowledge_agent.answer("How do I froth milk?")

    # Final answer is returned with its citation.
    assert result["answer"] == answer_text
    assert f"({SOURCE}, page 8)" in result["answer"]

    # Retrieved context is labelled with source/page; weak hit filtered out.
    assert len(result["contexts"]) == 1
    context = result["contexts"][0]
    assert f"[{SOURCE}, page 8]" in context
    assert f"[{SOURCE}, page 9]" in context
    assert "page 15" not in context
    assert "Descaling indicator" not in context

    # Two LLM turns: the first sees the system prompt and the knowledge tools...
    assert len(calls) == 2
    first = calls[0]
    assert first["tools"] == KNOWLEDGE_TOOLS
    assert first["messages"][0]["role"] == "system"
    assert "Cite the source and page" in first["messages"][0]["content"]
    assert first["messages"][1] == {"role": "user", "content": "How do I froth milk?"}

    # ...the second is fed the cited context as the tool result.
    tool_msgs = _tool_messages(calls[1]["messages"])
    assert tool_msgs == [
        {"role": "tool", "tool_call_id": "call_1", "content": context}
    ]

    # Qdrant was queried on the right collection with the LLM's query.
    client.query_points.assert_called_once()
    assert client.query_points.call_args.kwargs["collection_name"] == COLLECTION_NAME
    retrieve._embedder.embed.assert_called_once_with(["how to froth milk"])


@pytest.mark.parametrize(
    "hits",
    [
        pytest.param(
            [
                ("Warranty terms and conditions.", 22, 0.41),
                ("Safety warnings.", 3, 0.33),
            ],
            id="low-scores",
        ),
        pytest.param([], id="no-hits"),
    ],
)
def test_refuses_when_retrieval_scores_are_low(scripted_llm, fake_qdrant, hits):
    fake_qdrant(hits)
    refusal = "I'm sorry, I don't have that information in the manual."
    calls = scripted_llm(
        tool_call_response("store opening hours"),
        final_response(refusal),
    )

    result = knowledge_agent.answer("What are your store opening hours?")

    # The only context is the explicit "nothing relevant" signal...
    assert result["contexts"] == [NO_INFO]

    # ...which is exactly what the LLM is given; no weak passages leak through.
    tool_msgs = _tool_messages(calls[1]["messages"])
    assert tool_msgs == [{"role": "tool", "tool_call_id": "call_1", "content": NO_INFO}]
    for text, _, _ in hits:
        assert text not in tool_msgs[0]["content"]
    assert "page" not in tool_msgs[0]["content"]

    # The agent is instructed to refuse, and returns the refusal uncited.
    system_prompt = calls[0]["messages"][0]["content"]
    assert "say you don't have that information" in system_prompt
    assert result["answer"] == refusal
    assert "page" not in result["answer"]
