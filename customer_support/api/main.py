"""
main.py — the FastAPI application for the customer-support platform.

Exposes the two supervisor patterns, the refund approval endpoints, escalations,
and infra health checks. Versioned routes live under /v1 via an APIRouter prefix;
/health and /ready are unversioned infra endpoints.
"""

from fastapi import APIRouter, FastAPI, HTTPException
from sqlalchemy import text

from customer_support.db.session import engine
from pydantic import BaseModel

from customer_support.supervisor.conversation import chat as conversation_chat
from customer_support.supervisor.router_supervisor import handle as router_handle
from customer_support.supervisor.orchestrator import handle as orchestrator_handle
from customer_support.db.conversations_repository import ConversationNotFound, delete_stale_conversations
from customer_support.db.repository import list_escalations, list_customers
from customer_support.db.orders_repository import create_order_with_payment


app = FastAPI(title="Customer Support Platform", version="1.0.0")

# All versioned API routes hang off this router and get a /v1 prefix.
v1 = APIRouter(prefix="/v1")


# --- Infra endpoints (unversioned) -----------------------------------------

@app.get("/health")
def health() -> dict:
    """Liveness: the process is up and serving."""
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    """Readiness: dependencies this service needs are reachable."""
    checks = {}

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "unavailable"

    ready = all(v == "ok" for v in checks.values())
    return {"ready": ready, "checks": checks}


class ChatRequest(BaseModel):
    question: str
    customer_id: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    agent: str | None = None
    status: str | None = None
    thread_id: str | None = None
    conversation_id: str | None = None


@v1.post("/chat/router", response_model=ChatResponse)
def chat_router(req: ChatRequest) -> ChatResponse:
    """Pattern 1: classify the question and dispatch to one specialist."""
    out = router_handle(req.question, req.customer_id)
    result = out["result"]
    return ChatResponse(
        answer=result.get("answer", ""),
        agent=out.get("agent"),
        status=result.get("status"),
        thread_id=result.get("thread_id"),
    )


@v1.post("/chat/orchestrator", response_model=ChatResponse)
def chat_orchestrator(req: ChatRequest) -> ChatResponse:
    """
        Pattern 2: supervisor LLM orchestrates the specialist teams as tools, 
        with conversation memory.
    """
    try:
        out = conversation_chat(req.question, req.customer_id, req.conversation_id)
    except ConversationNotFound:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ChatResponse(
        answer=out.get("answer", ""),
        agent=out.get("agent"),
        status=out.get("status"),
        thread_id=out.get("thread_id"),
        conversation_id=out.get("conversation_id"),
    )


# TODO: move behind a scheduler (cron/Celery) instead of manual trigger.
@v1.post("/conversations/cleanup")
def cleanup_conversations(inactive_hours: int = 24) -> dict:
    """Delete stale conversations (manual trigger for now)."""
    return {"deleted": delete_stale_conversations(inactive_hours)}


class OrderRequest(BaseModel):
    customer_id: str
    total: float
    currency: str = "AED"
    method: str = "card"


@v1.post("/orders")
def create_order(req: OrderRequest) -> dict:
    """Test helper: create an order + completed payment (stands in for checkout)."""
    return create_order_with_payment(req.customer_id, req.total, req.currency, req.method)


@v1.get("/escalations")
def get_escalations(status: str | None = None) -> list[dict]:
    """List escalation tickets (human view), optionally filtered by status."""
    return list_escalations(status)


@v1.get("/customers")
def get_customers() -> list[dict]:
    """List customers, so a tester can pick a customer_id for the demo."""
    return list_customers()


# (versioned routes are added in the next steps, then mounted)
app.include_router(v1)