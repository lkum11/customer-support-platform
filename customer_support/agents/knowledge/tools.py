"""
tools.py — tool functions the Knowledge agent can call.

Each function here is a real, executable tool. The LLM only decides to call one
(by the schema in schemas.py); this module actually runs it. For now there is a
single tool: search the manual via the RAG retrieval layer.
"""

from customer_support.config import RETRIEVAL_SCORE_THRESHOLD
from customer_support.rag.retrieve import search


def search_manual(query: str, top_k: int = 5) -> str:
    """Search the product manual and return formatted, citable context.

    Runs vector retrieval and renders the hits as a text block the LLM can read
    and cite. Each chunk is labelled with its source and page so the model can
    attribute its answer. If nothing clears the confidence threshold, says so
    explicitly, so the model can refuse rather than invent an answer.

    Args:
        query: What to look for in the manual.
        top_k: How many chunks to retrieve.

    Returns:
        A formatted string of retrieved chunks, or a clear "no relevant
        information" message when retrieval is weak.

    Example:
        [coffee_machine_manual.pdf, page 8]
        ImPORTANT NOTICE: After each use, wipe the steam wand and flush... 
        Put the froth nozzle on the end of the steam wand... Position the 
        head of the froth nozzle just under the surface of the milk...
    """
    results = search(query, top_k=top_k)

    # Drop low-confidence hits so the model isn't handed near-irrelevant text.
    strong = [r for r in results if r["score"] >= RETRIEVAL_SCORE_THRESHOLD]
    if not strong:
        return "No relevant information found in the manual for this query."

    blocks = []
    for r in strong:
        citation = f"[{r['source']}, page {r['page']}]"
        blocks.append(f"{citation}\n{r['text']}")
    return "\n\n---\n\n".join(blocks)