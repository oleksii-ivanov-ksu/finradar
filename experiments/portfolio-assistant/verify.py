"""Recreate the paper's comparisons from recorded data, without accessing any service."""

import argparse
import hashlib
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / "experiment/pilot"
MAIN = ROOT / "results/main"
QUESTIONS = {r["id"]: r for r in json.loads((PILOT / "questions_main.json").read_text())}
PRICES = json.loads((ROOT / "results/pricing_openrouter_2026-12-21.json").read_text())
MODELS = {
    "opus": "anthropic/claude-opus-5.5",
    "haiku": "anthropic/claude-haiku-5.5",
    "luna": "openai/gpt-6-luna",
    "gemini": "google/gemini-3.8-flash",
}
VARIANTS = ("A", "B", "C", "C+check")
WHAT_IF = {i for i, q in QUESTIONS.items() if q["group"] in {"direct", "free"}}
Index = dict[tuple[str, str, str], dict]


def rows(file: Path) -> list[dict]:
    """Load the archived JSON Lines records."""
    return [json.loads(line) for line in file.read_text().splitlines()]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_manifest(folder: Path, models: list[str]) -> None:
    manifest = json.loads((folder / "manifest.json").read_text())
    check(set(manifest["ids"]) == set(QUESTIONS), "Question IDs changed")
    check(set(manifest["models"]) == set(models), "Model list changed")
    for name, digest in manifest["files"].items():
        if name.startswith("../finradar/"):
            path = ROOT / "runtime" / name.removeprefix("../finradar/")
        else:
            path = ROOT / "experiment" / name.split("/experiment/")[1]
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Changed file: {name}")


def verify_summary(folder: Path) -> None:
    """Rebuild with the original reporting script in a temporary, disposable layout."""
    with tempfile.TemporaryDirectory() as temp:
        pilot = Path(temp) / "experiment/pilot"
        pilot.mkdir(parents=True)
        for file in ["questions_main.json", "references_main.json", "summarize.py"]:
            shutil.copyfile(PILOT / file, pilot / file)
        run = Path(temp) / "results/main" / folder.name
        shutil.copytree(folder / "answers", run / "answers")
        shutil.copyfile(folder / "scores.jsonl", run / "scores.jsonl")
        subprocess.run(
            [sys.executable, "-I", str(pilot / "summarize.py"), folder.name],
            env=dict(os.environ, QUESTION_SET="main"),
            stdout=subprocess.DEVNULL,
            check=True,
        )
        for file in ["SUMMARY.md", "author_review_key.json"]:
            check((folder / file).read_bytes() == (run / file).read_bytes(), f"Mismatch: {file}")


def verify_run(name: str, models: list[str]) -> tuple[Index, Index]:
    folder = MAIN / name
    verify_manifest(folder, models)
    raw = [item for f in (folder / "answers").glob("*.jsonl") for item in rows(f)]
    answers = {(r["model_key"], r["variant"], r["id"]): r for r in raw}
    grades = rows(folder / "scores.jsonl")
    scores = {(r["model"], r["variant"], r["id"]): r for r in grades}
    cache = {r["input_sha256"]: r["judge"] for r in rows(folder / "judge_cache.jsonl")}
    check(len(raw) == len(answers) and len(grades) == len(scores), "Duplicate records")
    check(set(answers) == set(itertools.product(models, VARIANTS[:3], QUESTIONS)), "Answers")
    check(set(scores) == set(itertools.product(models, VARIANTS, QUESTIONS)), "Scores")
    for (model, variant, qid), score in scores.items():
        record = answers[model, variant.split("+")[0], qid]
        check(record["question"] == QUESTIONS[qid]["question"], f"Question: {qid}")
        check(record["state"] == QUESTIONS[qid]["state"], f"Portfolio: {qid}")
        check(score["group"] == QUESTIONS[qid]["group"], f"Group: {qid}")
        text = record["delivered" if variant == "C+check" else "raw"]
        check(hashlib.sha256(text.encode()).hexdigest() == score["answer_sha256"], qid)
        check(score["judge"] == cache[score["input_sha256"]], f"Judge: {qid}")
    verify_summary(folder)
    print(f"{name}: {len(raw)} answers, {len(grades)} scores and summary verified", file=sys.stderr)
    return answers, scores


def table(title: str, columns: list[str], data: list[list]) -> str:
    body = [" | ".join(map(str, row)) for row in [columns, ["---"] * len(columns), *data]]
    return f"## {title}\n\n" + "\n".join(f"| {row} |" for row in body)


def paired(scores: Index, model: str) -> list:
    """Two-sided exact McNemar test, conditional on discordant B/C pairs."""
    counts = Counter(
        tuple(scores[model, v, q]["judge"]["correct"] for v in ("B", "C")) for q in WHAT_IF
    )
    b, c = counts[True, False], counts[False, True]
    n = b + c
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n)
    return [model, b, c, f"{p:.6f}"]


def cost(answers: Index, model: str, variant: str) -> list:
    records = [answers[model, variant, q] for q in QUESTIONS]
    prices = PRICES[MODELS[model]]
    inputs, outputs = [
        mean(sum(req[field] for req in r["requests"]) for r in records)
        for field in ("input_tokens", "output_tokens")
    ]
    usd = (
        inputs * prices["prompt_usd_per_million"] + outputs * prices["completion_usd_per_million"]
    ) / 1_000_000
    seconds = mean(r["seconds"] for r in records)
    return [model, variant, f"{seconds:.2f}", f"{inputs:.2f}", f"{outputs:.2f}", f"{usd:.6f}"]


def breakdown(scores: Index, key: str, ids: set[str], variants: tuple[str, ...]) -> str:
    body = []
    for group in sorted({QUESTIONS[q][key] for q in ids}):
        selected = [q for q in ids if QUESTIONS[q][key] == group]
        values = [
            " / ".join(
                str(sum(scores[m, v, q]["judge"]["correct"] for q in selected)) for v in variants
            )
            for m in MODELS
        ]
        body.append([group, len(selected), *values])
    return table(f"Correct by {key} ({' / '.join(variants)})", [key, "n", *MODELS], body)


def report(answers: Index, scores: Index) -> str:
    failed = [
        s
        for (_, v, q), s in scores.items()
        if q in WHAT_IF and v == "C" and not s["judge"]["correct"]
    ]
    held = [
        (scores[m, "C", q]["judge"]["correct"], scores[m, "C+check", q]["judge"]["correct"])
        for (m, v, q), r in answers.items()
        if v == "C" and r["held"]
    ]
    present = sum(r["required_numbers_present"] for r in failed)
    claims = sum(r["judge"]["category"] == "false_claim" for r in failed)
    parts = [
        "# Main experiment (main-1)\n\nEach count refers to one model and condition.",
        breakdown(scores, "group", set(QUESTIONS), VARIANTS),
        breakdown(scores, "type", WHAT_IF, ("B", "C")),
        table(
            "Paired exact McNemar test on 72 what-if questions",
            ["Model", "Only B correct", "Only C correct", "Two-sided p"],
            [paired(scores, m) for m in MODELS],
        ),
        table(
            "Means over 100 questions, uncached prices as of 2026-12-21",
            ["Model", "Variant", "Seconds", "Input tokens", "Output tokens", "USD"],
            [cost(answers, m, v) for m in MODELS for v in VARIANTS[:3]],
        ),
        f"Of {len(failed)} incorrect C answers to what-if questions, {present} contained "
        f"the required numbers. The evaluator classified {claims} as `false_claim`.",
        f"Across all questions the checker replaced {len(held)} drafts. "
        f"{held.count((False, True))} became correct, {held.count((True, False))} became incorrect, "
        f"{held.count((True, True))} stayed correct and {held.count((False, False))} stayed incorrect.",
    ]
    return "\n\n".join(parts) + "\n"


def show(qid: str, answers: Index, scores: Index) -> None:
    """Read a question, its target and the four models' evaluated answers."""
    print(QUESTIONS[qid]["question"])
    ref = json.loads((PILOT / "references_main.json").read_text())[qid]
    print("Reference:", ref.get("required", QUESTIONS[qid].get("expect")))
    for m, v in itertools.product(MODELS, VARIANTS):
        record = answers[m, v.split("+")[0], qid]
        verdict = scores[m, v, qid]["judge"]
        print(f"\n{m} {v} [{verdict['category']}]")
        print(record["delivered" if v == "C+check" else "raw"])
        print("Evaluator:", verdict["reason"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", help="show the evaluated texts, e.g. M004")
    args = parser.parse_args()
    if args.question and args.question not in QUESTIONS:
        parser.error("Expected a question ID from M001 to M100")
    check(len(QUESTIONS) == 100 and len(WHAT_IF) == 72, "Unexpected sample size")
    records, grades = verify_run("main-1", list(MODELS))
    verify_run("main-long", ["gemini"])
    if args.question:
        show(args.question, records, grades)
    else:
        sys.stdout.write(report(records, grades))
