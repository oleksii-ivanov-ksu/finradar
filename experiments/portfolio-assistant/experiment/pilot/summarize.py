"""Tables of a scored pilot run and a blind sample for the author. Runs on the host.

    python3 summarize.py <run name>
"""

import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = 24
MODELS = ["opus", "haiku", "luna", "gemini"]
VARIANTS = ["A", "B", "C", "C+check"]


def main() -> None:
    folder = HERE.parents[1] / "results" / os.environ.get("QUESTION_SET", "pilot") / sys.argv[1]
    rows = [json.loads(line) for line in (folder / "scores.jsonl").read_text().splitlines()]
    answers, attempts = {}, defaultdict(list)
    for path in sorted((folder / "answers").glob("*.jsonl")):
        for record in map(json.loads, path.read_text().splitlines()):
            attempts[record["model_key"], record["variant"]].append(record)
            if "raw" in record:
                answers[record["model_key"], record["variant"], record["id"]] = record
    suffix = "_main" if os.environ.get("QUESTION_SET") == "main" else ""
    questions = {q["id"]: q for q in json.loads((HERE / f"questions{suffix}.json").read_text())}

    table = defaultdict(list)
    for row in rows:
        table[row["model"], row["variant"]].append(row)
    full = len({(r["model"], r["variant"], r["id"]) for r in rows}) == len(MODELS) * len(VARIANTS) * len(questions)
    lines = [f"# Main set, run {sys.argv[1]}" + ("" if full else " (PART of the set: not a result)"), ""]
    if not suffix:
        lines = [f"# Pilot {sys.argv[1]}", "", "Pilot answers are for debugging, not results.", ""]
    for title, keep in (
        ("All questions", lambda r: True),
        ("What-if questions (direct and free)", lambda r: r["group"] in {"direct", "free"}),
        ("Ambiguous and unanswerable", lambda r: r["group"] in {"ambiguous", "unanswerable"}),
    ):
        lines += [f"## {title}: correct by the evaluator", ""]
        lines += ["| Model | " + " | ".join(VARIANTS) + " |", "|---" * (len(VARIANTS) + 1) + "|"]
        for model in MODELS:
            cells = []
            for variant in VARIANTS:
                chosen = [r for r in table[model, variant] if keep(r)]
                right = sum(bool(r["judge"]["correct"]) for r in chosen)
                cells.append(f"{right}/{len(chosen)}")
            lines.append(f"| {model} | " + " | ".join(cells) + " |")
        lines.append("")

    lines += ["## Error categories", "", "| Variant | Categories |", "|---|---|"]
    for variant in VARIANTS:
        found = Counter(
            r["judge"]["category"]
            for r in rows
            if r["variant"] == variant and not r["judge"]["correct"]
        )
        lines.append(f"| {variant} | " + ", ".join(f"{k} {v}" for k, v in found.most_common()) + " |")

    lines += ["", "## Cost per answer (mean)", "", "| Model | Variant | Answers | Requests | Input | Output | Seconds | Time or tool budget used up | Numbers checked | Held |", "|---|---|" + "---:|" * 8]
    for model in MODELS:
        for variant in ("A", "B", "C"):
            chosen = [r for (m, v, _), r in answers.items() if m == model and v == variant]
            if not chosen:
                continue
            mean = lambda f: sum(map(f, chosen)) / len(chosen)  # noqa: E731
            lines.append(
                f"| {model} | {variant} | {len(chosen)} | {mean(lambda r: len(r['requests'])):.1f} | "
                f"{mean(lambda r: sum(q['input_tokens'] for q in r['requests'])):.0f} | "
                f"{mean(lambda r: sum(q['output_tokens'] for q in r['requests'])):.0f} | "
                f"{mean(lambda r: r['seconds']):.1f} | {sum(bool(r.get('budget_hit')) for r in chosen)} | "
                f"{sum(r['checked'] for r in chosen)} | {sum(r['held'] for r in chosen)} |"
            )

    lines += ["", "## Failures over all attempts", "", "| Model | Variant | Attempts without an answer | Requests in them | Failed tool calls |", "|---|---|---:|---:|---:|"]
    for model in MODELS:
        for variant in ("A", "B", "C"):
            tried = attempts.get((model, variant))
            if not tried:
                continue
            lost = [r for r in tried if "raw" not in r]
            broken = sum(not c.get("ok") for r in tried for c in r.get("tools", []))
            lines.append(f"| {model} | {variant} | {len(lost)} | {sum(len(r['requests']) for r in lost)} | {broken} |")

    # the same question and model under two variants: who is right where the other is not
    right = {(r["model"], r["variant"], r["id"]): r["judge"]["correct"] for r in rows}
    what_ifs = sorted({r["id"] for r in rows if r["group"] in {"direct", "free"}})
    everything = sorted({r["id"] for r in rows})
    for title, first, second, ids in (
        ("Model-written code (B) and the ready tool (C, before the check), what-ifs", "B", "C", what_ifs),
        ("Before and after the number check (C and C+check), all questions", "C", "C+check", everything),
    ):
        lines += ["", f"## Paired: {title}", "", f"| Model | Both right | Only {first} | Only {second} | Neither |", "|---|---:|---:|---:|---:|"]
        for model in MODELS:
            pairs = Counter(
                (right[model, first, i], right[model, second, i])
                for i in ids if (model, first, i) in right and (model, second, i) in right
            )
            if pairs:
                lines.append(
                    f"| {model} | {pairs[True, True]} | {pairs[True, False]} | {pairs[False, True]} | {pairs[False, False]} |"
                )

    disagree = [
        r
        for r in rows
        if r["required_numbers_present"] is not None
        and r["judge"]["correct"]
        and not r["required_numbers_present"]
    ]
    lines += ["", f"Evaluator said correct although a required number is missing: {len(disagree)}."]
    (folder / "SUMMARY.md").write_text("\n".join(lines) + "\n")

    rng = random.Random(20261213)
    # C+check enters only where the person saw another text than the draft, i.e. the held answers
    drafts = {(r["model"], r["id"]): r.get("answer_sha256") for r in rows if r["variant"] == "C"}
    pool = [
        r for r in rows
        if r["judge"]["category"] != "no_answer"
        and (r["variant"] != "C+check" or r["answer_sha256"] != drafts.get((r["model"], r["id"])))
    ]
    wrong = [r for r in pool if not r["judge"]["correct"]]
    right = [r for r in pool if r["judge"]["correct"]]
    chosen = rng.sample(wrong, min(SAMPLE // 2, len(wrong)))
    chosen += rng.sample(right, min(SAMPLE - len(chosen), len(right)))
    rng.shuffle(chosen)
    sheet = [
        f"# Перевірка відповідей: {'основний набір' if suffix else 'пілот'}",
        "",
        "Модель, варіант і оцінка програми приховані. Впишіть у рядок «Ваша оцінка»: правильно /",
        "неправильно і, якщо неправильно, що саме не так. Еталон обчислено програмою.",
        "",
    ]
    key = {}
    for number, row in enumerate(chosen, 1):
        item = questions[row["id"]]
        record = answers[row["model"], row["variant"].replace("+check", ""), row["id"]]
        references = json.loads((HERE / f"references{suffix}.json").read_text())[row["id"]]
        if "changes" in item:
            expected = "; ".join(
                f"{name}: {references['before'][name]}% → {value}%"
                for name, value in references["required"].items()
            )
            after = {r["ticker"]: (r["before_pct"], r["after_pct"]) for r in references["result"]["rows"]}
            after["cash"] = references["result"]["cash_before_pct"], references["result"]["cash_after_pct"]
            expected += "\n\nУвесь перерахунок: " + "; ".join(f"{n} {a}% → {b}%" for n, (a, b) in after.items())
        else:
            expected = item["expect"]
        sheet += [
            f"## {number}. {item['question']}",
            "",
            f"**Еталон:** {expected}",
            "",
            "**Відповідь:**",
            "",
            *[f"> {line}" for line in record["delivered" if row["variant"] == "C+check" else "raw"].splitlines()],
            "",
            "**Ваша оцінка:** ",
            "",
        ]
        key[number] = {k: row[k] for k in ("id", "model", "variant", "judge")}
    if not (folder / "author_review.md").exists():  # marks already written stay
        (folder / "author_review.md").write_text("\n".join(sheet) + "\n")
        (folder / "author_review_key.json").write_text(json.dumps(key, indent=2) + "\n")
    print((folder / "SUMMARY.md").read_text())


if __name__ == "__main__":
    main()
