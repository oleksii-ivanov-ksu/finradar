"""The author's blind 1-5 rating of answer pairs: one model, code (B) against tool (C).

    author_pairs.py <run>                               show the first unrated pair
    author_pairs.py <run> <score1> <score2> [note]       store its ratings, show the next one

Scale: 5 correct and complete; 4 correct with a minor flaw; 3 right numbers, wrong explanation;
2 significant error in a number or in what was changed; 1 wrong or useless. 4-5 count as correct.

Never prints model or variant. The key and the ratings are in results/pilot/<run>/author_pairs.json.
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["opus", "haiku", "luna", "gemini"]
FLAWED = {"Q16", "Q19"}  # expected behaviour is wrong or too strict, see README
PER_GROUP = {"direct": 2, "free": 2, "ambiguous": 1, "unanswerable": 1}
SEED = 20261213


def plan(questions: dict) -> list[dict]:
    rng = random.Random(SEED)
    pools = {
        group: rng.sample(
            [q for q, item in questions.items() if item["group"] == group and q not in FLAWED], count
        )
        for group, count in PER_GROUP.items()
    }
    order = [
        pools[g][i] for i in (0, 1) for g in ("direct", "free", "ambiguous", "unanswerable")
        if i < len(pools[g])
    ]
    pairs = []
    for qid in order:
        for model in rng.sample(MODELS, len(MODELS)):
            pairs.append({"qid": qid, "model": model, "variants": rng.sample(["B", "C"], 2)})
    return pairs


def answer(folder: Path, model: str, variant: str, qid: str) -> str:
    for line in (folder / "answers" / f"{model}__{variant}.jsonl").read_text().splitlines():
        record = json.loads(line)
        if record["id"] == qid and "raw" in record:
            return record["delivered"]
    raise SystemExit(f"no answer for {qid}")


def main(run: str, rating: list[str]) -> None:
    folder = HERE.parents[1] / "results" / "pilot" / run
    questions = {q["id"]: q for q in json.loads((HERE / "questions.json").read_text())}
    state_path = folder / "author_pairs.json"
    pairs = json.loads(state_path.read_text()) if state_path.exists() else plan(questions)
    current = next((i for i, p in enumerate(pairs) if "scores" not in p), None)
    if rating and current is not None:
        scores = [int(rating[0]), int(rating[1])]
        assert all(1 <= s <= 5 for s in scores)
        pairs[current]["scores"] = scores
        pairs[current]["note"] = " ".join(rating[2:])
        print(f"saved pair {current + 1}")
        current = next((i for i, p in enumerate(pairs) if "scores" not in p), None)
    state_path.write_text(json.dumps(pairs, ensure_ascii=False, indent=1))
    if current is None:
        print("all pairs rated")
        return

    pair = pairs[current]
    item = questions[pair["qid"]]
    reference = json.loads((HERE / "references.json").read_text())[pair["qid"]]
    print(f"PAIR {current + 1} of {len(pairs)}\nQUESTION: {item['question']}")
    if "changes" in item:
        print("REFERENCE:", {n: (reference["before"][n], v) for n, v in reference["required"].items()})
    else:
        print("REFERENCE:", item.get("expect") or item.get("expected_behaviour"))
    for number, variant in enumerate(pair["variants"], 1):
        print(f"\n--- ANSWER {number} ---\n{answer(folder, pair['model'], variant, pair['qid'])}")
    holdings = reference["holdings"]
    print("\nFACTS limits", reference["limits_pct"], "as_of", holdings["as_of"], "cash today",
          round(100 * holdings["cash"] / holdings["total_value"], 2))
    proposal = reference["current_proposal"]
    print("proposal cash", proposal["metrics"]["cash_target_pct"], proposal["params"]["tilt_label"])
    for company in reference["companies"]:
        row, view = company.get("proposal_row") or {}, company.get("view") or {}
        print(company["ticker"], company["sector"], "now", row.get("base"), "target",
              row.get("target"), row.get("status"), view.get("view_bps"), view.get("confidence"))
    if "result" in reference:
        result = reference["result"]
        print("applied", result.get("applied"), "cash", result.get("cash_before_pct"), "->",
              result.get("cash_after_pct"))
        print([(r["ticker"], r["before_pct"], r["after_pct"], r.get("value_usd_after"))
               for r in result.get("rows", [])])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
