"""
chunk.py — Docling document to clean chunks with metadata.

Single responsibility: split a parsed Docling document into retrieval chunks
using HybridChunker (structure-aware, so tables and sections stay whole),
attach metadata, and drop boilerplate. No parsing, no embedding.
"""

import re

from docling.chunking import HybridChunker
from docling.datamodel.document import DoclingDocument
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from transformers import AutoTokenizer

from customer_support.config import EMBED_MODEL, MAX_TOKENS

# Chunks whose text is pure ManualsLib boilerplate, not product knowledge.
JUNK_MARKERS = ["other manualslib projects", "manuals search engine"]


def _clean(text: str) -> str:
    """Strip image placeholders and the repeated download footer."""
    text = text.replace("<!-- image -->", "")
    text = re.sub(r"Downloaded from.*?manuals search engine", "", text, flags=re.I)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _is_junk(text: str) -> bool:
    low = text.lower()
    return any(marker in low for marker in JUNK_MARKERS)


def _page(chunk) -> int | None:
    """First page number this chunk came from, if Docling recorded it."""
    try:
        for item in chunk.meta.doc_items:
            for prov in item.prov:
                return prov.page_no
    except (AttributeError, IndexError):
        pass
    return None


def _section(chunk) -> str | None:
    """The section heading(s) this chunk sits under."""
    headings = getattr(chunk.meta, "headings", None)
    return headings[0] if headings else None


def chunk_document(doc: DoclingDocument, source: str) -> list[dict]:
    """Split a parsed document into clean chunks with metadata.

    Args:
        doc: The parsed DoclingDocument from parse.py.
        source: Source filename, stored on each chunk for provenance.

    Returns:
        List of chunk dicts: {id, text, source, page, section}.
    """
    # Make the chunker token-aware for OUR embedding model, so no chunk
    # exceeds the model's 512-token limit (avoids silent truncation) and
    # headings aren't split off from their body.
    tokenizer = HuggingFaceTokenizer(
        tokenizer=AutoTokenizer.from_pretrained(EMBED_MODEL),
        max_tokens=MAX_TOKENS,
    )
    chunker = HybridChunker(tokenizer=tokenizer)
    chunks = []
    for raw in chunker.chunk(doc):
        text = _clean(raw.text)
        if not text or _is_junk(text):
            continue
        chunks.append(
            {
                "id": len(chunks),
                "text": text,
                "source": source,
                "page": _page(raw),
                "section": _section(raw),
            }
        )
    return chunks