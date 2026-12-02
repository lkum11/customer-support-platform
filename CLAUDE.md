# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup and commands

All modules are run as packages **from the repo root** (`python3 -m ...`). Paths such as `documents/coffee_machine_manual.pdf`, `data/chunks.json` and `eval/golden_set.json` are relative to the repo root. Use the local virtualenv in `venv/` (Python 3.13).

```bash
source venv/bin/activate
pip install -r requirements.txt        # note: faker and python-dotenv are imported but not listed

docker compose up -d                   # Qdrant (:6333) + Postgres 16 (:5432, cs_user/cs_password)

alembic upgrade head                   # app tables (alembic/env.py reads DATABASE_URL from config)
python3 -m customer_support.db.init_checkpointer   # LangGraph checkpoint tables, once per env
python3 -m customer_support.db.seed                # deterministic known rows (Alice/Bob/Carol); --extra N adds Faker rows
python3 -m customer_support.rag.ingest             # PDF -> Docling -> chunks -> Qdrant (first run downloads Docling models)

uvicorn customer_support.api.main:app --reload     # API; /health, /ready, /v1/...
```

Config is in `customer_support/config.py`, which loads `.env` (`OPENAI_API_KEY` is required: `llm/client.py` raises at import without it). The Postgres creds in `.env.example` do not match `docker-compose.yml`; the config defaults (`cs_user`/`cs_password`) match compose.

Migrations: `alembic revision --autogenerate -m "..."` against `customer_support/db/models.py`. `alembic/env.py` excludes LangGraph's `checkpoint*` tables from autogenerate, so don't add migrations for them.

### Tests and evaluation

Unit tests run fully offline: the LLM (`agents.base.chat`) and the Qdrant client/embedder in `rag/retrieve.py` are faked, and no API key or Docker is needed. See `tests/test_knowledge_agent.py` for the pattern, including the import-time stubbing that `retrieve.py` and `llm/client.py` require.

```bash
pytest                                                                       # all unit tests (pytest.ini sets pythonpath)
pytest tests/test_knowledge_agent.py::test_refuses_when_retrieval_scores_are_low   # single test
```

Evals hit the real services:

```bash
python3 -m eval.run_eval     # retrieval hit@3/hit@5 vs eval/golden_set.json; writes eval/results/retrieval_<ts>.json
python3 -m eval.run_ragas    # Knowledge-agent faithfulness + answer_correctness (LLM judge; needs OPENAI_API_KEY)
python3 -m customer_support.rag.retrieve   # ad-hoc retrieval check
```

`RETRIEVAL_SCORE_THRESHOLD` (0.5) is only a junk floor: eval showed off-topic scores overlap real questions, so refusing out-of-manual questions is the Knowledge agent prompt's job, not the threshold's.

## Architecture

A multi-agent customer-support system for one product (a coffee machine). Its parts are specialist agents, two supervisor patterns over them, Postgres for business data and durable agent state, and Qdrant for RAG over the product manual.

### LLM access
Every LLM call goes through `llm/client.py:chat()` (LiteLLM, OpenAI function-calling format, model `gpt-4o-mini` from config). Never call a provider SDK directly.

### Specialist agents (`customer_support/agents/`)
Each exposes `answer(question, ...) -> dict` with at least `"answer"`.
- **knowledge**: RAG over the manual via the `search_manual` tool. It must cite source and page and refuse when the manual has no answer. It takes no `customer_id`.
- **billing**: read-only `get_payments`.
- **knowledge** and **billing** use the shared loop `agents/base.py:run_agent()`. That loop calls the LLM, runs the requested tools under RBAC and repeats, up to `MAX_AGENT_STEPS`. An agent supplies its name, prompt, tool schemas (`schemas.py`), registry (`tools.py`) and `injected_args`.
- **orders**: a **LangGraph** `StateGraph` (`orders/graph.py`) with a Postgres checkpointer (`orders/agent.py`). `issue_refund` routes to `request_refund_node`, which creates an idempotent pending refund and calls `interrupt()` to pause for human approval. `agent.resume(thread_id, decision, approved_by)` continues the thread, even after a restart. State must stay plain dicts so it can be serialized. `answer()` returns `status: "pending_approval"` and a `thread_id` when paused. `resume()` is not yet exposed through the API.
- **escalation**: deterministic, with no LLM. It creates an escalation ticket and returns a hand-off message.

### Security invariants (enforced in code, not trusted to the LLM)
- **Identity injection**: `customer_id` never appears in an LLM-facing tool schema. It is injected by code: `injected_args` in `base.py` overrides LLM args, the orchestrator passes it to its adapters, and orders uses graph state. Data access also checks ownership (e.g. `order["customer_id"] != state["customer_id"]`).
- **RBAC**: `agents/rbac.py:AGENT_PERMISSIONS` maps each agent to its allowed tools. Every tool execution calls `check_permission` first, including inside each orders graph node. A new tool must be added there or it will be denied.
- **Refund idempotency**: the key is `customer_id:order_id:amount`, and `create_pending_refund` returns the existing row when the unique constraint is hit.

### Supervisors (`customer_support/supervisor/`)
- **Pattern 1, router** (`router.py` + `router_supervisor.py`, `POST /v1/chat/router`): one forced-function-call classification into `knowledge|billing|orders|escalation`, falling back to escalation, then dispatch to exactly one agent. Stateless.
- **Pattern 2, orchestrator** (`orchestrator.py`, `POST /v1/chat/orchestrator`): a supervisor LLM tool loop whose tools are the agents, wrapped as adapters in `orchestrator_tools.py` with the uniform signature `(question, customer_id) -> dict` and schemas in `orchestrator_schemas.py`. If any team returns `pending_approval`, the loop **short-circuits** and returns the structured result directly, so the `thread_id` never passes through the LLM. `conversation.py` wraps the orchestrator with Postgres-backed memory (last 5 turns, ownership checked on load and `ConversationNotFound` mapped to 404).

When adding a new specialist, wire it into the router's `ROUTES`/prompt, `router_supervisor.handle`, the orchestrator adapters/schemas/`TOOL_REGISTRY`, and RBAC.

### Data layer (`customer_support/db/`)
- `session.py` holds the single engine and the `get_session()` context manager, which commits or rolls back.
- Repositories (`repository.py`, `*_repository.py`) return plain dicts, not ORM objects, to agents and the API.
- Models are `Customer`, `Order`, `Payment`, `Refund`, `Escalation` and `Conversation`. Currency is AED.

### RAG pipeline (`customer_support/rag/`)
This is single-responsibility modules chained by `ingest.py`: `parse` (Docling), then `chunk` (cleaned chunks with page/section metadata, saved to `data/chunks.json`), then `embed` (fastembed `BAAI/bge-small-en-v1.5`, 384-dim, 512-token limit), then Qdrant collection `coffee_manual`. On the query side, `retrieve.search()` must use the same embedding model. It loads the embedder and Qdrant client at import time.

`scripts/` and `scratch/` hold one-off PDF extraction experiments and are not part of the app.
