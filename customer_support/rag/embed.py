"""
embed.py — chunks to vectors, stored in Qdrant.

Single responsibility: embed each chunk's text with a local model (FastEmbed,
free/offline) and upsert the vectors + text + metadata into a Qdrant collection.
No parsing, no chunking.
"""

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from customer_support.config import QDRANT_URL, EMBED_MODEL, VECTOR_SIZE


MODEL_NAME = EMBED_MODEL
VECTOR_SIZE = VECTOR_SIZE


def embed_and_store(
    chunks: list[dict],
    collection_name: str,
    qdrant_url: str = QDRANT_URL,
) -> None:
    """Embed chunks and store them in a Qdrant collection.

    Args:
        chunks: List of chunk dicts from chunk.py {id, text, source, page, section}.
        collection_name: Qdrant collection to write into.
        qdrant_url: Where Qdrant is running (Docker, local by default).
    """
    embedder = TextEmbedding(model_name=MODEL_NAME)
    client = QdrantClient(url=qdrant_url)

    # Fresh collection each run so re-ingesting is deterministic (idempotent).
    client.recreate_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )

    texts = [c["text"] for c in chunks]
    vectors = list(embedder.embed(texts))  # one vector per chunk, in order

    points = [
        PointStruct(
            id=chunk["id"],
            vector=vector.tolist(),
            payload={
                "text": chunk["text"],
                "source": chunk["source"],
                "page": chunk["page"],
                "section": chunk["section"],
            },
        )
        for chunk, vector in zip(chunks, vectors)
    ]

    client.upsert(collection_name=collection_name, points=points)
    print(f"stored {len(points)} vectors in '{collection_name}'")