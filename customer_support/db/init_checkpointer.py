"""
init_checkpointer.py — one-time provisioning of LangGraph's checkpoint tables.

Run once per environment (like a migration step), not per request:
    python3 -m customer_support.db.init_checkpointer

Creates the checkpoint tables the Postgres checkpointer needs. Idempotent.
"""

from langgraph.checkpoint.postgres import PostgresSaver

from customer_support.config import CHECKPOINTER_DB_URL


def main() -> None:
    with PostgresSaver.from_conn_string(CHECKPOINTER_DB_URL) as checkpointer:
        checkpointer.setup()
    print("checkpointer tables ready")


if __name__ == "__main__":
    main()