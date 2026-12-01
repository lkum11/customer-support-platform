"""
config.py — central configuration for the RAG pipeline.

One place for paths, names, and connection settings so parse/chunk/embed/ingest
and the later retrieval + agents all read the same values.
"""

import os
from dotenv import load_dotenv

load_dotenv()   # reads .env into environment

# LLM (generation)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
LLM_MODEL = "gpt-4o-mini"

# Source document
PDF_PATH = "documents/coffee_machine_manual.pdf"

# Where inspectable chunks are written
CHUNKS_PATH = "data/chunks.json"

# Embedding model (local, free, offline)
# BAAI/bge-small-en-v1.5 -> 384-dimensional vectors.
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
VECTOR_SIZE = 384
MAX_TOKENS = 512   # bge-small-en-v1.5 hard limit

# Qdrant
QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "coffee_manual"

# Junk floor only. Eval (2026-11-17) showed off-topic (0.62) overlaps real
# questions (0.61-0.88), so refusal is handled by the agent prompt, not this.
RETRIEVAL_SCORE_THRESHOLD = 0.5   # chunks below this are treated as irrelevant

# Agent
MAX_AGENT_STEPS = 5

# Postgres
POSTGRES_USER = os.getenv("POSTGRES_USER", "cs_user")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "cs_password")
POSTGRES_DB = os.getenv("POSTGRES_DB", "customer_support")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")

DATABASE_URL = (
    f"postgresql+psycopg2://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

# LangGraph checkpointer (plain psycopg3 URL — no +psycopg2)
CHECKPOINTER_DB_URL = (
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)
