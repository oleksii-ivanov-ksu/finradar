"""How stable is the evaluator: 80 answers of a run, each judged three times.

20 questions x variants B and C x 2 models, models balanced. Resumable.
"""

import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

import score  # sets Django up
from common import QUESTIONS, load

MODELS = ["opus", "haiku", "luna", "gemini"]
REPEATS = 3


def sample() -> list[tuple[str, str, str]]:
    return [
        (item["id"], MODELS[(i + shift) % 4], variant)
        for i, item in enumerate(QUESTIONS)
        for variant, shift in (("B", 0), ("C", 1), ("B", 2), ("C", 3))
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    folder = Path("/results") / args.run
    items = {q["id"]: q for q in QUESTIONS}
    references = load("references")
    answers = {}
    for path in (folder / "answers").glob("*.jsonl"):
        for record in map(json.loads, path.read_text().splitlines()):
            if "raw" in record:
                answers[record["id"], record["model_key"], record["variant"]] = record

    out = folder / "stability.jsonl"
    done = {}
    if out.exists():
        for row in map(json.loads, out.read_text().splitlines()):
            done[row["id"], row["model"], row["variant"], row["repeat"]] = row["judge"]
    lock = threading.Lock()

    def run(job: tuple) -> None:
        qid, model, variant, repeat = job
        record = answers[qid, model, variant]
        verdict = score.judge(score.judge_input(items[qid], references[qid], record, record["raw"]))
        row = {"id": qid, "model": model, "variant": variant, "repeat": repeat, "judge": verdict}
        with lock, out.open("a", encoding="utf-8") as handle:
            done[job] = verdict
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    jobs = [(*key, r) for key in sample() for r in range(REPEATS)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(run, [j for j in jobs if j not in done]))

    split, pairs, differ, same_text = [], 0, 0, 0
    for key in sample():
        verdicts = [done[(*key, r)] for r in range(REPEATS)]
        values = [v["correct"] for v in verdicts]
        same_text += len({v["reason"] for v in verdicts}) == 1
        for a, b in combinations(values, 2):
            pairs += 1
            differ += a != b
        if len(set(values)) > 1:
            split.append((key, items[key[0]]["group"], values, verdicts))
    correct = [sum(done[(*key, r)]["correct"] for key in sample()) for r in range(REPEATS)]
    print("answers", len(sample()), "correct per repeat", correct)
    print("not unanimous", len(split), "single judgments differ", differ, "of", pairs, "pairs")
    print("answers with word-for-word equal reasons in all repeats", same_text)
    for key, group, values, verdicts in split:
        wrong = next(v for v in verdicts if not v["correct"])
        print(f"{key[0]} {key[1]} {key[2]} [{group}] {values}: {wrong['reason']}")


if __name__ == "__main__":
    main()
