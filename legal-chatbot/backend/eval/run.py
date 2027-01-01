"""Measure search quality on questions with known answers. Needs no Gemini key.

    python -m eval.run

hit@1 / hit@5: how often a right section is first / among the first five.
"held out" questions were written after the search was tuned, so they give the fairer score.
MRR: the average of 1/rank of the first right section, so higher means closer to the top.
"""

import json
from pathlib import Path

from app.config import settings
from app.search.retriever import Retriever

QUESTIONS = Path(__file__).parent / "questions.jsonl"


def main() -> None:
    cases = [json.loads(line) for line in QUESTIONS.read_text("utf-8").splitlines()]
    retriever = Retriever()
    unknown = {s for case in cases for s in case["expected"]} - set(retriever.sections)
    assert not unknown, f"Not in the saved sections: {sorted(unknown)}"

    groups = {
        "tuned": [c for c in cases if c["expected"] and not c.get("held_out")],
        "held out": [c for c in cases if c.get("held_out")],
    }
    for name, group in groups.items():
        ranks, answered = [], 0
        for case in group:
            found = retriever.search(case["question"], top_k=5)
            ids = [s.section_id for s in found.sources]
            rank = next((n for n, id_ in enumerate(ids, 1) if id_ in case["expected"]), None)
            ranks.append(rank)
            answered += found.confident
            if rank is None:
                print(f"miss: {case['question']}\n      want {case['expected']}, got {ids}")
        total = len(group)
        print(f"{name}: {total} questions, {answered} answered, "
              f"hit@1 {sum(r == 1 for r in ranks) / total:.2f}, "
              f"hit@5 {sum(r is not None for r in ranks) / total:.2f}, "
              f"MRR {sum(1 / r for r in ranks if r) / total:.2f}\n")

    off_topic = [case for case in cases if not case["expected"]]
    refused = sum(not retriever.search(case["question"]).confident for case in off_topic)
    print(f"unrelated: refused {refused} of {len(off_topic)} "
          f"(min_similarity = {settings.min_similarity})")


if __name__ == "__main__":
    main()
