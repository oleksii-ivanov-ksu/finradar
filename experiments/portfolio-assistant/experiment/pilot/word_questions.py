"""Word the free-form questions with two models that are neither tested nor the evaluator.

Runs on the host after ``make_questions.py``; fills the empty questions of ``questions_main.json``
in place, half by each model, and keeps the raw replies in ``wording_replies.json``.
"""

import json
import os
import re
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WRITERS = ["mysubs/claudecode/claude-sonnet-5-5", "mysubs/codex/gpt-6.1-terra"]
SYSTEM = """You write questions the way a private investor types them to a portfolio assistant in \
a chat. For each item write one question in English: one to three sentences, casual and natural, \
with varied openings and lengths.

Each item has "change" (the hypothetical change) and "ask_about" (what the person wants to know).
- State exactly that change, with the same numbers. It must stay clear whether a limit is for a \
single company or for an industry sector, and which level of trust is meant.
- Ask about exactly the things in "ask_about", no more. Use everyday company names, no ticker symbols.
- Ask what percentage of the whole portfolio each of those would be under the change: not money amounts, not only whether they rise or fall.
- Do not use the words "signal", "tilt", "filing influence" or "target weight".
- Add no other condition and no second change.

Reply with JSON only: {"<id>": "<question>", ...}"""


def ask(model: str, briefs: dict) -> dict:
    key = os.environ["GATEWAY_KEY"]
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(briefs, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        "http://localhost:4000/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        text = json.load(response)["choices"][0]["message"]["content"]
    return json.loads(re.search(r"\{.*\}", text, re.DOTALL).group())


def main() -> None:
    path = HERE / "questions_main.json"
    items = json.loads(path.read_text())
    empty = [i for i in items if i["group"] == "free" and not i["question"]]
    if not empty:
        print("nothing to word")
        return
    replies_path = HERE / "wording_replies.json"
    replies = {}
    for number, model in enumerate(WRITERS):
        mine = empty[number :: len(WRITERS)]
        replies[model] = ask(model, {i["id"]: i["brief"] for i in mine})
        for item in mine:
            item["question"] = replies[model][item["id"]].strip()
            item["writer"] = model.split("/")[-1]
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")
    if len(empty) < sum(i["group"] == "free" for i in items):
        old = json.loads(replies_path.read_text())  # keep the replies of the earlier part
        replies = {model: {**old.get(model, {}), **new} for model, new in replies.items()}
    replies_path.write_text(json.dumps(replies, indent=2, ensure_ascii=False) + "\n")
    print("worded", len(empty))


if __name__ == "__main__":
    main()
