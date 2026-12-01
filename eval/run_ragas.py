"""
run_ragas.py — generation-quality evaluation of the Knowledge agent.

Runs each answerable golden question through the agent, then scores the answers
with Ragas:
  - faithfulness: are the answer's claims supported by the retrieved contexts?
    (catches hallucination)
  - answer_correctness: does the answer match the ground-truth expected answer?
    (catches wrong answers)

Negative cases (no expected answer, the agent should refuse) are excluded here;
refusal is covered by the retrieval eval and manual checks.

Run from repo root:  python3 -m eval.run_ragas
Requires Qdrant running and OPENAI_API_KEY set (Ragas uses an LLM judge).
"""

import json

from datasets import Dataset
from ragas import evaluate
from ragas.metrics import faithfulness, answer_correctness

from customer_support.agents.knowledge.agent import answer

GOLDEN_PATH = "eval/golden_set.json"


def build_dataset() -> Dataset:
    """Run the agent on each answerable question and assemble the eval dataset."""
    with open(GOLDEN_PATH) as f:
        golden = json.load(f)

    questions, answers, contexts, ground_truths = [], [], [], []
    for item in golden:
        # Skip negative cases (no ground-truth answer to grade against).
        if item["source_page"] is None:
            continue

        result = answer(item["question"])
        questions.append(item["question"])
        answers.append(result["answer"])
        contexts.append(result["contexts"])  # list of retrieved context strings
        ground_truths.append(item["expected_answer"])
        print(f"  ran q{item['id']}")

    return Dataset.from_dict(
        {
            "question": questions,
            "answer": answers,
            "contexts": contexts,
            "ground_truth": ground_truths,
        }
    )


def main() -> None:
    print("Running agent on golden questions...")
    dataset = build_dataset()

    print("Scoring with Ragas (LLM judge)...")
    # Faithfulness uses: answer + contexts (“is the answer supported by what was retrieved?”)
    # Correctness uses: answer + ground_truth (“does the answer match the expected one?”)

    # TODO: answer_correctness ~0.53 — spot-check 3 answers (high + low scorers) to confirm 
    # it's terse reference answers vs real errors; enrich expected_answer fields and re-measure.
    # Faithfulness 0.85 is the primary guardrail.
    scores = evaluate(dataset, metrics=[faithfulness, answer_correctness])

    print("\nRESULTS")
    print(scores)


if __name__ == "__main__":
    main()