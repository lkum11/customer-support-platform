"""
ingest.py — orchestrator: PDF -> parse -> chunk -> embed -> Qdrant.

Runs the RAG ingestion pipeline end to end. Holds no logic of its own; it wires
the single-responsibility modules together and saves chunks for inspection.

Run from repo root:  python3 -m customer_support.rag.ingest
Requires Qdrant running (Docker) and the Docling models (first-run download).
"""

import json
import os

from customer_support import config
from customer_support.rag.parse import parse_pdf
from customer_support.rag.chunk import chunk_document
from customer_support.rag.embed import embed_and_store


def main() -> None:
    # 1. Parse: messy PDF -> structured Docling document
    print("1/3 parsing PDF with Docling...")
    doc = parse_pdf(config.PDF_PATH)

    # 2. Chunk: document -> clean chunks with metadata
    print("2/3 chunking...")
    source = os.path.basename(config.PDF_PATH)
    chunks = chunk_document(doc, source)
    print(f"    {len(chunks)} chunks produced")

    # Save chunks so we can inspect them independently of the vector store
    os.makedirs(os.path.dirname(config.CHUNKS_PATH), exist_ok=True)
    with open(config.CHUNKS_PATH, "w") as f:
        json.dump(chunks, f, indent=2, ensure_ascii=False)
    print(f"    chunks saved to {config.CHUNKS_PATH}")

    # 3. Embed + store in Qdrant
    print("3/3 embedding and storing in Qdrant...")
    embed_and_store(chunks, config.COLLECTION_NAME, config.QDRANT_URL)

    print("done.")


if __name__ == "__main__":
    main()