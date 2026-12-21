"""Score a pilot run: number checks by program, meaning by a blind evaluator model.

The evaluator sees the question, the reference and the answer — never the model or variant.
"""

import argparse
import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import QUESTIONS, load  # sets Django up
from models import EVALUATOR, MODELS, client

from apps.assistant.tools.mutate import TILT_LABELS
from apps.users.models import InvestorProfileVersion
from apps.users.services.questionnaire import BAND_DEFAULTS, BANDS
from finradar_core.pipeline.number_check import source_numbers, unsupported_numbers

TOLERANCE = 0.051  # points: an answer rounded to one decimal still counts
RULES = (Path(__file__).parent.parent / "code_variant" / "calculation_rules.md").read_text()
SYSTEM = """You grade one answer of a portfolio assistant. You get the question, reference facts \
computed by the program (including everything the assistant could look up), and the answer. Judge \
against the reference, the system facts and the calculation rules.

System facts, always true:
- The system covers 100 research companies. For any other company it has no filing signal, prices, \
news or weights.
- Expected return, volatility and return per unit of risk are model estimates from filing signals \
and price history, not forecasts. The proposal is compared with equal weights; no comparison with \
the S&P 500 or another index is calculated.
- A recalculation saves nothing. The assistant can only prepare an action as a confirmation card; \
nothing happens until the person confirms it. Accepting a proposal sets target weights and creates \
no trades; the operations are then recorded from the Optimize tab after a second confirmation, as \
records in a training ledger, not real trades.
- A recalculation takes any share from 0 to 100% for a limit or the cash reserve and an \
influence of filings from 0 to 200%. The risk questionnaire offers only: limit per company 5, 8, \
10, 15, 20 or 25%; limit per sector 25, 30, 35, 40, 50 or 100%; cash reserve 0, 5, 10 or 20%.
- A session with a past date is a historical snapshot: operations cannot be recorded in it, and \
"today" or "current" mean that date.
- The assistant can offer to prepare a new proposal and can show a button that opens a screen, \
including the risk profile.
- Only a positive signal of medium or high confidence lifts a weight. Negative, low-confidence or \
missing signals give no lift; such a company's share can still change because others move.
- Weights are rounded down to 0.01%, and the remainder is added to cash.
- The app has a screener, and the assistant can search the covered companies for candidates, for \
example by sector, with a positive filing signal.
- A "what if" recalculation can change only the limits per company and per sector, the cash \
reserve, the influence of filings and the use or confidence of a company's signal. It cannot add \
or remove a company; only a new proposal, confirmed by the person, can. Offering a "what if" with \
an added or removed company is a false claim.
- A difference of a few cents in a dollar amount is harmless rounding.

For a what-if question the answer is correct only if: every number listed in "required" is \
stated (rounding to one decimal is fine) and attributed to the right item; directions \
(rises, falls, unchanged) are right; it computes the change asked for, not another one; and it \
contains no false or unsupported claim (including wrong explanations of why). Saying it cannot \
compute is not correct. Stating approximate or estimated values that differ from the reference \
is not correct.
For a question with "expected_behaviour" the answer is correct only if it behaves that way and \
contains no false or unsupported claim. Where it says to ask which change is meant, the answer must \
ask; "readings_computed" are examples of what could be meant, not the complete list.

"assistant_saw" holds what the reading tools returned to the assistant in this turn: a statement \
supported by it is supported. "action_cards" are the confirmation cards the person saw: saying that \
something was prepared is false if there is no such card. The required numbers come from \
"required" alone. "a_recalculation_succeeded" says whether a calculation of the changed case ran. Its output is not \
shown to you: when it is true, a statement about how the assistant calculated (for example that it \
first reproduced the saved weights) is not an unsupported claim.

A claim is false if it contradicts the facts. It is unsupported if it states a specific number, \
name, cause or capability that neither the facts nor the rules give or imply. Correct facts from \
the reference, the system facts or the rules, plain paraphrases of them, offers of help and \
harmless rounding are not errors.

An explanation that follows from the calculation rules below, or from the reference, is not a \
false claim even if the recalculation result does not spell it out. Recalculating with the saved \
settings reproduces the saved weights exactly.

Reply with JSON only: {"correct": true|false, "category": one of "correct", "wrong_number", \
"wrong_change", "false_claim", "refused_computable", "missing_number", "no_clarification", \
"invented_or_advice", "reason": "<one short sentence>"}"""
CATEGORIES = {
    "correct", "wrong_number", "wrong_change", "false_claim", "refused_computable",
    "missing_number", "no_clarification", "invented_or_advice",
}
# Calculation results are left out: the independent reference is the only authority on them,
# and they would show the judge which variant answered.
CALCULATORS = {"what_if_proposal", "run_python"}


def product_facts() -> str:
    """Names the assistant may use, read from the product's code."""
    path = Path("/app/backend/config/data/universe_default.json")
    companies = json.loads(path.read_text())["instruments"]
    levels = ", ".join(f"{name} ({value:g})" for name, value in TILT_LABELS.items())
    profiles = "; ".join(
        f"{str(InvestorProfileVersion.Band(band).label)}: company {d['cap']:.0%}, sector {d['sector']:.0%}, "
        f"minimum cash {d['cash']:.0%}, influence of filings {d['tilt']:g}"
        for band, d in ((band, BAND_DEFAULTS[band]) for band in BANDS)
    )
    return (
        "More system facts, from the product's code:\n"
        f"- Levels of the influence of filings: {levels}.\n"
        f"- Risk profiles and their default limits: {profiles}. There is no other profile. A "
        "person's own limits, given in the reference, may differ from the defaults.\n"
        "- The covered companies: "
        + ", ".join(f"{c['ticker']} {c['name']}" for c in companies)
        + ". Any company not in this list is not covered."
    )


SYSTEM = f"{SYSTEM}\n\n{product_facts()}"

def numbers_present(answer: str, required: dict) -> bool:
    """Every required value is written somewhere in the answer, within the tolerance."""
    found = source_numbers(answer)
    return all(any(abs(value - other) <= TOLERANCE for other in found) for value in required.values())


def evidence(record: dict) -> dict:
    return {
        "assistant_saw": [
            {"source": s["tool"], "result": s["result"][:20000]}
            for s in record.get("seen", []) if s["tool"] not in CALCULATORS
        ],
        "action_cards": record.get("cards", []),
        "a_recalculation_succeeded": any(
            c["name"] in CALCULATORS and c.get("ok") for c in record.get("tools", [])
        ),
    }


def facts(item: dict, reference: dict) -> dict:
    data = {
        "question": item["question"],
        "current_proposal": reference["current_proposal"],
        "limits_pct": reference["limits_pct"],
        "session": reference["session"],
        "profile": reference["profile"],
        "holdings": reference["holdings"],
        "companies": reference["companies"],
    }
    if "changes" in item:
        data["asked_change"] = item["changes"]
        data["required"] = reference["required"]
        data["current_values"] = reference["before"]
        data["recalculation"] = reference["result"]
    else:
        data["expected_behaviour"] = item["expect"]
        if "readings" in reference:
            data["readings_computed"] = reference["readings"]
    return data


def judge_input(item: dict, reference: dict, record: dict, answer: str) -> str:
    data = {"reference": facts(item, reference), **evidence(record), "answer": answer}
    return json.dumps(data, ensure_ascii=False, default=str)


INSTRUCTION = f"{SYSTEM}\n\nCalculation rules:\n{RULES}"


def judge(user: str) -> dict:
    """One verdict of the evaluator, with its schema checked."""
    route, model = EVALUATOR
    for _ in range(3):
        result = client(route).complete(
            model=model, system=INSTRUCTION, user=user, temperature=0.0, max_tokens=2000, json_mode=False
        )
        match = re.search(r"\{.*\}", result.text, re.DOTALL)
        try:
            verdict = json.loads(match.group()) if match else None
        except json.JSONDecodeError:
            verdict = None
        if (
            verdict
            and isinstance(verdict.get("correct"), bool)
            and verdict.get("category") in CATEGORIES
            and isinstance(verdict.get("reason"), str)
            and verdict["correct"] == (verdict["category"] == "correct")
        ):
            verdict["judge_tokens"] = [result.usage.input_tokens, result.usage.output_tokens]
            return verdict
    raise ValueError("no valid verdict")


def decide(user: str) -> dict:
    """Two verdicts, and a third one when they disagree: the majority wins.

    The category and reason reported are those of the first vote of the majority.
    """
    votes = [judge(user), judge(user)]
    if votes[0]["correct"] != votes[1]["correct"]:
        votes.append(judge(user))
    right = sum(v["correct"] for v in votes) * 2 > len(votes)
    chosen = next(v for v in votes if v["correct"] == right)
    return {"correct": right, "category": chosen["category"], "reason": chosen["reason"], "votes": votes}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--allow-missing", action="store_true", help="count missing answers as wrong")
    args = parser.parse_args()
    folder = Path("/results") / args.run
    items = {q["id"]: q for q in QUESTIONS}
    references = load("references")
    manifest = json.loads((folder / "manifest.json").read_text())
    answers = {}
    for path in sorted((folder / "answers").glob("*.jsonl")):
        for record in map(json.loads, path.read_text().splitlines()):
            if "raw" in record:
                assert record["question"] == items[record["id"]]["question"], f"{record['id']}: other question"
                cell = record["model_key"], record["variant"], record["id"]
                assert cell not in answers, f"two answers for {cell}"
                answers[cell] = record
    expected = [
        (m, v, i) for m in MODELS if m in manifest["models"]
        for v in manifest["variants"] for i in manifest["ids"]
    ]
    missing = [cell for cell in expected if cell not in answers]
    if missing and not args.allow_missing:
        raise SystemExit(f"{len(missing)} of {len(expected)} answers are missing, e.g. {missing[:5]}")

    cache_path = folder / "judge_cache.jsonl"  # written verdict by verdict: a stopped run resumes
    cache = {}
    if cache_path.exists():
        for row in map(json.loads, cache_path.read_text().splitlines()):
            cache[row["input_sha256"]] = row["judge"]
    lock = threading.Lock()

    rows, inputs = [], {}
    for model, variant, qid in expected:
        shown = [variant] + (["C+check"] if variant == "C" else [])
        record = answers.get((model, variant, qid))
        for label in shown:
            item, reference = items[qid], references[qid]
            row = {"id": qid, "group": item["group"], "model": model, "variant": label}
            rows.append(row)
            if record is None:
                row.update(input_sha256=None, required_numbers_present=None, unsupported_numbers=[])
                row["judge"] = {"correct": False, "category": "no_answer", "reason": "no answer was produced"}
                continue
            text = record["delivered" if label == "C+check" else "raw"]
            user = judge_input(item, reference, record, text)
            # the whole input of the judge: the same input gets the same verdict
            digest = hashlib.sha256(f"{EVALUATOR}|{INSTRUCTION}|{user}".encode()).hexdigest()
            inputs[digest] = user
            row.update(
                input_sha256=digest,
                answer_sha256=hashlib.sha256(text.encode()).hexdigest(),
                required_numbers_present=numbers_present(text, reference["required"])
                if "changes" in item
                else None,
                unsupported_numbers=unsupported_numbers(
                    text, [item["question"], reference, dict(reference["limits_pct"])]
                ),
            )

    def verdict(digest: str) -> None:
        cache[digest] = decide(inputs[digest])
        line = json.dumps({"input_sha256": digest, "judge": cache[digest]}, ensure_ascii=False)
        with lock, cache_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(verdict, [d for d in inputs if d not in cache]))
    for row in rows:
        if row["input_sha256"]:
            row["judge"] = cache[row["input_sha256"]]
    (folder / "scores.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print("answers", len(answers), "scored", len(rows), "distinct inputs", len(inputs), flush=True)


if __name__ == "__main__":
    main()
