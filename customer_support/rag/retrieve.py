"""
retrieve.py — the query side of RAG.

Single responsibility: embed a user query with the SAME model used at ingest
time and return the most similar chunks from Qdrant, with their metadata and
similarity score. No answer generation — that belongs to the agent layer.
"""

from fastembed import TextEmbedding
from qdrant_client import QdrantClient

from customer_support.config import (
    QDRANT_URL,
    COLLECTION_NAME,
    EMBED_MODEL,
)

# Built once at import, reused across queries (loading the model is expensive).
_embedder = TextEmbedding(model_name=EMBED_MODEL)
_client = QdrantClient(url=QDRANT_URL)


def search(query: str, top_k: int = 5) -> list[dict]:
    """Return the top_k chunks most similar to the query.

    Args:
        query: The user's question.
        top_k: How many chunks to return.

    Returns:
        List of dicts: {text, page, source, section, score}, best first.
    """
    # Query must be embedded with the same model as the stored chunks.
    query_vector = next(_embedder.embed([query])).tolist()

    hits = _client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=top_k,
        with_payload=True,
    ).points

    return [
        {
            "text": h.payload["text"],
            "page": h.payload["page"],
            "source": h.payload["source"],
            "section": h.payload["section"],
            "score": h.score,
        }
        for h in hits
    ]


if __name__ == "__main__":
    # Quick manual smoke test
    for r in search("How do I froth milk?", top_k=3):
        print(f"[score {r['score']:.3f}] p{r['page']} | {r['section']}")
        print(f"  {r['text'][:100]}...\n")