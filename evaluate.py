"""Evaluate retrieval and answer behavior on the same labeled questions."""

import argparse
import csv
import json
from functools import lru_cache
from pathlib import Path

from engine import ROOT, TrailIndex

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split",
        choices=["dev", "test", "coverage", "expansion", "tier1"],
        default="test",
    )
    parser.add_argument(
        "--writer", type=Path, help="Evaluate local Qwen as well as direct evidence"
    )
    parser.add_argument("--verifier", type=Path, default=ROOT / "models/verifier")
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    with (ROOT / "eval/questions.tsv").open() as f:
        cases = [
            r for r in csv.DictReader(f, delimiter="\t") if r["split"] == args.split
        ]
    index = TrailIndex()
    index.search = lru_cache(maxsize=None)(index.search)
    writer = None
    if args.writer:
        from writer import LocalWriter

        writer = LocalWriter(args.writer, args.verifier)
    report = {"split": args.split, "questions": len(cases), "metrics": {}, "cases": []}
    for mode, gen in [("vector", None), ("hybrid", None)] + (
        [("hybrid", writer)] if writer else []
    ):
        name = mode + (" + Qwen" if gen else "")
        rows = []
        for case in cases:
            park, q = case["park"], case["question"]
            expected = case["expected"]
            accepted = (
                case["acceptable_passages"].split(",") if expected == "answered" else []
            )
            ranked = [index.rows[i]["id"] for i, _ in index.search(q, park, mode)]
            result = index.answer(q, park, mode, gen)
            ids = [c["id"] for c in result.citations]
            response = (
                result.message or " ".join(c["passage"] for c in result.citations)
            ).lower()
            fact_ok = all(
                f.lower() in response for f in case["required_facts"].split("|")
            )
            correct = result.status == expected and (
                not accepted or (bool(set(accepted) & set(ids)) and fact_ok)
            )
            rows.append(
                {
                    "mode": name,
                    "question": q,
                    "park": park,
                    "expected": expected,
                    "actual": result.status,
                    "expected_ids": accepted,
                    "retrieved": ranked[:3],
                    "cited": ids,
                    "ok": correct,
                    "fact_check": fact_ok if accepted else None,
                    "answer": response,
                    "answer_mode": result.mode,
                    "attributed": bool(ids)
                    and all(c in index.rows for c in result.citations),
                }
            )
        positive = [r for r in rows if r["expected"] == "answered"]
        negative = [r for r in rows if r["expected"] != "answered"]
        answered = [r for r in rows if r["actual"] == "answered"]

        def hits(row, k):
            return bool(set(row["expected_ids"]) & set(row["retrieved"][:k]))

        report["metrics"][name] = {
            "hit@1": f"{sum(hits(r, 1) for r in positive)}/{len(positive)}",
            "hit@3": f"{sum(hits(r, 3) for r in positive)}/{len(positive)}",
            "supported_correct": f"{sum(r['ok'] for r in positive)}/{len(positive)}",
            "correct_referrals_or_abstentions": f"{sum(r['ok'] for r in negative)}/{len(negative)}",
            "exact_citation_attribution": f"{sum(r['attributed'] for r in answered)}/{len(answered)}",
        }
        report["cases"].extend(rows)
    print(json.dumps(report["metrics"], indent=2))
    for r in report["cases"]:
        if not r["ok"]:
            print(r["mode"], r["question"], r["actual"], r["cited"])
    if args.save:
        args.save.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
