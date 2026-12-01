"""
run_eval.py — retrieval evaluation against the golden set.

Runs every golden question through retrieval and measures hit-rate: did a chunk
from the expected page appear in the top-k results? Reports hit@3 and hit@5.
Negative cases (answer not in the manual) pass when the top score is below
RETRIEVAL_SCORE_THRESHOLD.

Each run is saved to eval/results/retrieval_<UTC timestamp>.json so runs can
be compared over time.

Run from repo root:  python3 -m eval.run_eval
Requires Qdrant running and the collection ingested.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from customer_support.config import (
    COLLECTION_NAME,
    EMBED_MODEL,
    RETRIEVAL_SCORE_THRESHOLD,
)
from customer_support.rag.retrieve import search

GOLDEN_PATH = Path("eval/golden_set.json")
RESULTS_DIR = Path("eval/results")
TOP_K = 5


def expected_pages(item) -> set[int]:
    """Return the 1-based pages that count as a hit.

    A list means the answer spans pages. None means a negative case (no page).
    """

    idx = item["source_page"]
    if idx is None:
        return set()
    return set(idx) if isinstance(idx, list) else {idx}


def is_hit(results, wanted_pages, top_k) -> bool:
    """Did any of the top_k results come from an expected page?"""
    for r in results[:top_k]:
        if r["page"] in wanted_pages:
            return True
    return False


def is_negative_correct(results, top_k) -> bool:
    """Negative case passes if nothing is retrieved with high confidence."""
    top = results[:top_k]
    if not top:
        return True
    return max(r["score"] for r in top) < RETRIEVAL_SCORE_THRESHOLD


def save_results(rows, hits_3, hits_5, run_at) -> Path:
    """Write the full run (config, summary, per-question rows) to a timestamped JSON file."""
    
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"retrieval_{run_at.strftime('%Y%m%d_%H%M%S')}.json"

    total = len(rows)
    report = {
        "run_at": run_at.isoformat(),
        "config": {
            "embed_model": EMBED_MODEL,
            "collection": COLLECTION_NAME,
            "top_k": TOP_K,
            "score_threshold": RETRIEVAL_SCORE_THRESHOLD,
            "golden_set": str(GOLDEN_PATH),
        },
        "summary": {
            "total": total,
            "hit@3": hits_3,
            "hit@5": hits_5,
            "hit@3_rate": round(hits_3 / total, 3),
            "hit@5_rate": round(hits_5 / total, 3),
        },
        "rows": rows,
    }
    path.write_text(json.dumps(report, indent=2))
    return path


def main() -> None:
    golden = json.loads(GOLDEN_PATH.read_text())
    run_at = datetime.now(timezone.utc)

    rows = []
    for item in golden:
        results = search(item["question"], top_k=TOP_K)
        wanted = expected_pages(item)

        if not wanted:
            hit3 = hit5 = is_negative_correct(results, TOP_K)
        else:
            hit3 = is_hit(results, wanted, 3)
            hit5 = is_hit(results, wanted, 5)

        rows.append(
            {
                "id": item["id"],
                "shape": item["shape"],
                "question": item["question"],
                "wanted": sorted(wanted) or "none",
                "got_pages": [r["page"] for r in results[:TOP_K]],
                "top_score": round(results[0]["score"], 4) if results else None,
                "hit@3": hit3,
                "hit@5": hit5,
            }
        )

    # Per-question detail
    print("id | shape  | h@3 | h@5 | top | want   | got")
    for r in rows:
        h3 = "Y" if r["hit@3"] else "."
        h5 = "Y" if r["hit@5"] else "."
        print(f"{r['id']} | {r['shape']} | {h3} | {h5} | {r['top_score']} | {r['wanted']} | {r['got_pages']}")

    # Overall
    total = len(rows)
    hits_3 = sum(1 for r in rows if r["hit@3"])
    hits_5 = sum(1 for r in rows if r["hit@5"])
    print(f"\nOVERALL  hit@3 {hits_3}/{total}   hit@5 {hits_5}/{total}")

    path = save_results(rows, hits_3, hits_5, run_at)
    print(f"Saved: {path}")


if __name__ == "__main__":
    main()