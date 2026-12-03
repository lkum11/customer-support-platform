# Customer Support Platform

A production-shaped, multi-agent customer support backend. A supervisor LLM coordinates specialist agents (Knowledge, Billing, Orders, Escalation), each with its own tools and permissions. Refunds pause for human approval in a durable LangGraph workflow that survives restarts.

Built to answer one question properly: what does it take to run an LLM agent system the way a real company would, with RAG over messy documents, enforced permissions, guarded writes, evaluation and a versioned API.

---

## Architecture

```mermaid
flowchart TB
    Client([Client / Swagger]) --> API

    subgraph API["FastAPI  /v1"]
        R1["/chat/orchestrator"]
        R2["/chat/router"]
        R3["/refunds  approve / reject"]
        R4["/escalations  /customers  /orders"]
        R5["/health  /ready"]
    end

    R1 --> CONV["Conversation memory<br/>(last 5 turns, ownership check)"]
    CONV --> ORCH["Orchestrator<br/>supervisor LLM, agents-as-tools"]
    R2 --> ROUTER["Router supervisor<br/>classify, then dispatch"]

    ORCH --> KA & BA & OA & EA
    ROUTER --> KA & BA & OA & EA

    subgraph AGENTS["Specialist agents  (RBAC checked before every tool call)"]
        KA["Knowledge<br/>search_manual"]
        BA["Billing<br/>get_payments (read-only)"]
        OA["Orders  (LangGraph)<br/>get_order, get_customer_orders,<br/>issue_refund"]
        EA["Escalation<br/>creates ticket, no LLM"]
    end

    KA --> QD[("Qdrant<br/>manual chunks")]
    BA --> PG[("PostgreSQL<br/>customers, orders, payments,<br/>refunds, escalations, conversations")]
    OA --> PG
    OA --> CP[("LangGraph checkpoints<br/>(Postgres)")]
    EA --> PG
    R3 --> OA

    ORCH -. LiteLLM .-> LLM{{"LLM (gpt-4o-mini)"}}
    ROUTER -. LiteLLM .-> LLM
    KA -. LiteLLM .-> LLM
    BA -. LiteLLM .-> LLM
    OA -. LiteLLM .-> LLM
```

### Refund approval flow

```mermaid
sequenceDiagram
    participant C as Customer
    participant API as FastAPI
    participant O as Orchestrator
    participant G as Orders graph
    participant DB as Postgres
    participant H as Human reviewer

    C->>API: "Refund my last order, it arrived damaged"
    API->>O: handle(question, customer_id)
    O->>G: ask_orders
    G->>DB: ownership check, create refund (status=requested, idempotency key)
    G-->>G: interrupt(), state checkpointed by thread_id
    G-->>O: pending_approval + thread_id
    O-->>API: short-circuit (thread_id never passes through an LLM)
    API-->>C: "Your refund is pending review"
    H->>API: POST /v1/refunds/{id}/approve
    API->>G: resume(thread_id, decision)
    G->>DB: refund completed (decided_at, approved_by)
```

### RAG ingestion (run once per document)

```mermaid
flowchart LR
    PDF["Messy PDF<br/>2-up pages, tables, step grids"] --> P["Docling<br/>layout-aware parse"]
    P --> CH["HybridChunker<br/>structure + 512-token aware"]
    CH --> E["FastEmbed<br/>bge-small, 384-dim"]
    E --> Q[("Qdrant")]
```

---

## Key design decisions

| Area | Decision | Why |
|---|---|---|
| Parsing | Docling over plain text extraction | Inspected real output first: plain text destroyed tables and braided side-by-side procedures (`scripts/inspect_extraction.py`) |
| Chunking | Docling HybridChunker, 512-token cap | Keeps tables and step lists whole; cap matches the embedding model's limit |
| Embeddings | FastEmbed `BAAI/bge-small-en-v1.5` | Free, local, swappable by config |
| LLM gateway | LiteLLM | Provider-agnostic, so moving to Azure OpenAI is a config change |
| Permissions | RBAC at the tool-execution chokepoint | Defense in depth: even if an agent is shown the wrong tool, the call is blocked |
| Identity | `customer_id` injected from trusted context | The LLM never sees or chooses whose data it reads |
| Guarded writes | LangGraph `interrupt()` + Postgres checkpointer | Refund approval survives restarts; `thread_id` links refund row to its paused graph |
| Idempotency | Unique idempotency key on refunds | Retried requests return the existing refund instead of creating a duplicate |
| Supervisors | Both router and agents-as-tools orchestrator | Router is cheap and predictable; orchestrator handles multi-team questions and writes one reply |
| Refund pause | Code-level short-circuit in the orchestrator | Durable approval state is never relayed or reworded by an LLM |
| Memory | Postgres JSONB, last 5 turns, ownership check | Bounded context, no cross-customer leakage, retention columns for cleanup |
| Schema | Alembic autogenerate only, never hand-edited | Models are the source of truth; naming convention matches Postgres defaults |

---

## Evaluation

**Retrieval** (`eval/run_eval.py`): 15-question golden set written from the manual, including an off-topic negative case. Each run is saved to `eval/results/` with config and per-question scores.

| Metric | Result |
|---|---|
| hit@3 | 13/15 |
| hit@5 | 14/15 (all answerable questions) |

The only miss is the negative case. Its top score (0.62) overlaps real questions (0.61–0.88), so a score threshold cannot reject it. Refusal is handled by the Knowledge agent's grounding prompt instead, with 0.5 kept only as a junk floor.

**Generation** (`eval/run_ragas.py`): Ragas `faithfulness` and `answer_correctness` over the same golden set, using an LLM judge.

---

## Tech stack

Python 3.13 · FastAPI · Pydantic · LangGraph + `langgraph-checkpoint-postgres` · LiteLLM (gpt-4o-mini) · Docling · FastEmbed · Qdrant · PostgreSQL 16 · SQLAlchemy 2.0 · Alembic · Ragas · Docker Compose

---

## Project structure

```
customer_support/
  config.py
  rag/          parse, chunk, embed, ingest, retrieve
  llm/          LiteLLM client
  agents/       base loop, rbac, knowledge/, billing/, orders/ (LangGraph), escalation/
  supervisor/   router, router_supervisor, orchestrator, orchestrator_tools, conversation
  db/           models, session, repositories, seed, init_checkpointer
  api/          FastAPI app
alembic/        migrations
eval/           golden set, retrieval eval, Ragas eval, saved results
scripts/        data-inspection evidence
```

---

## Getting started

**Prerequisites:** Python 3.13, Docker, an OpenAI API key.

```bash
git clone https://github.com/lkum11/customer-support-platform.git
cd customer-support-platform
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env              # add your OPENAI_API_KEY
docker compose up -d              # Postgres + Qdrant
```

**Database:**
```bash
alembic upgrade head                              # business tables
python3 -m customer_support.db.init_checkpointer  # LangGraph checkpoint tables
python3 -m customer_support.db.seed               # sample customers, orders, payments
```

**Knowledge base:** the coffee machine manual is third-party content, so it is not committed. Download the Dualit 3-in-1 coffee machine manual from ManualsLib, save it as `documents/coffee_machine_manual.pdf`, then:
```bash
python3 -m customer_support.rag.ingest
```

**Run:**
```bash
uvicorn customer_support.api.main:app --reload
```
Open `http://localhost:8000/docs` for Swagger.

**Evaluate:**
```bash
python3 -m eval.run_eval
python3 -m eval.run_ragas
```

---

## Try it

`POST /v1/chat/orchestrator`
```json
{ "question": "How do I froth milk?", "customer_id": "<id from GET /v1/customers>", "conversation_id": null }
```

Refund loop: ask the orchestrator to refund an order, then `GET /v1/refunds?status=requested`, then `POST /v1/refunds/{refund_id}/approve` with `{"approved_by": "agent_jane"}`.

---

## Roadmap

- Observability on Azure (OpenTelemetry → Application Insights)
- Azure OpenAI via LiteLLM, Key Vault, managed identity
- SSE streaming responses
- Audit log, guardrails, API authentication
- Targeted safety tests + GitHub Actions CI
- Multi-stage Docker image and deployment
- Load testing
