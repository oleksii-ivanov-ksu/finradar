"""Ask Sofia the pilot questions with one model in one variant; resumable.

A: no recalculation; B: model-written code; C: the ready recalculation tool (with the number
check, whose held text is kept so that C is scored before and after it).
"""

import argparse
import json
import time
from pathlib import Path

from common import QUESTIONS, STATES, SUFFIX, load, session, snapshot  # sets Django up
from models import MAX_TOKENS, MODELS, client

from django.conf import settings

from apps.assistant.services import ChatService, chat_service

PRODUCT_RULE = (
    "Prefer calling a tool over guessing. Never state a number you did not get from a tool "
    "result in this conversation."
)
EXPERIMENT_RULE = (
    "Prefer calling a tool over guessing. You may calculate from the data your tools return; "
    "if you cannot calculate a number reliably, say so instead of guessing."
)


def configure(variant: str) -> None:
    assert PRODUCT_RULE in chat_service.TOOLS_PROMPT, "the product instruction changed"
    chat_service.TOOLS_PROMPT = chat_service.TOOLS_PROMPT.replace(PRODUCT_RULE, EXPERIMENT_RULE)
    # every setting that tells the variants apart is set here, not taken from the environment
    settings.LLM_ASSISTANT_TOOLS_ENABLED = True
    settings.LLM_ASSISTANT_NUMBER_CHECK_ENABLED = True
    settings.LLM_ASSISTANT_WHAT_IF_ENABLED = variant == "C"
    if variant == "B":
        import code_tool

        code_tool.register(Path("/exchange"))


def same_portfolios() -> None:
    """The references must describe the portfolios the assistant is about to read."""
    references = load("references")
    for item in QUESTIONS:
        expected = references[item["id"]].get("snapshot_sha256")
        assert expected or not SUFFIX, "the references of the main set carry no snapshot checksum"
        if expected:
            assert snapshot(item["state"])["sha256"] == expected, f"{item['state']}: other portfolio"
    assert STATES


def ask(model_key: str, item: dict) -> dict:
    route, model = MODELS[model_key]
    llm = client(route)
    original = llm.complete_tools
    requests: list[dict] = []
    failures: list[str] = []
    seen: list[dict] = []  # tool results the model had when it wrote its answer

    def logged(**kwargs):
        kwargs["max_tokens"] = MAX_TOKENS
        messages = kwargs["messages"]
        names = {
            call["id"]: call["function"]["name"]
            for m in messages if m["role"] == "assistant"
            for call in m.get("tool_calls") or []
        }
        seen[:] = [
            {"tool": names.get(m["tool_call_id"]), "result": m["content"]}
            for m in messages if m["role"] == "tool"
        ]
        started = time.monotonic()
        try:
            result = original(**kwargs)
        except Exception as exc:
            failures.append(f"{type(exc).__name__}: {exc}"[:500])
            raise
        requests.append(
            {
                "seconds": round(time.monotonic() - started, 2),
                "finish_reason": result.finish_reason,
                "input_tokens": result.usage.input_tokens,
                "output_tokens": result.usage.output_tokens,
                "tool_calls": [{"name": c.name, "arguments": c.arguments} for c in result.tool_calls],
                "text": result.text,
                "tool_names": [t["function"]["name"] for t in kwargs.get("tools") or []],
            }
        )
        return result

    llm.complete_tools = logged
    cleanup = ChatService._resolve
    context: list = []

    def resolve(answer, views, citations):
        context[:] = [views, list(citations)]
        return cleanup(answer, views, citations)

    ChatService._resolve = staticmethod(resolve)
    started = time.monotonic()
    try:
        message, error = ChatService(client=llm, model=model).ask(session(item["state"]), item["question"])
    finally:
        ChatService._resolve = staticmethod(cleanup)
    record = {
        "id": item["id"],
        "model_key": model_key,
        "model": model,
        "seconds": round(time.monotonic() - started, 2),
        "requests": requests,
        "error": error or "",
        "failures": failures,
        "question": item["question"],
        "state": item["state"],
    }
    if message:
        check = next((c for c in message.tool_calls if c["name"] == "number_check"), None)
        held = bool(check and not check["ok"])
        record.update(
            delivered=message.text,
            # a held draft is shown as the person would have seen it without the check
            raw=cleanup(check["held_text"], *context)[0] if held else message.text,
            held=held,
            checked=bool(check),
            tools=[c for c in message.tool_calls if c["name"] != "number_check"],
            seen=seen,
            cards=[
                {k: block["data"].get(k) for k in ("tool", "title_key", "params", "blockers")}
                for block in message.blocks or [] if block["type"] == "pending_action"
            ],
            budget_hit=any(not r["tool_names"] for r in requests)
            or any(c.get("error") == "budget" for c in message.tool_calls),
        )
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--variant", choices=["A", "B", "C"], required=True)
    parser.add_argument("--ids", nargs="*")
    args = parser.parse_args()
    configure(args.variant)
    same_portfolios()
    path = Path("/results") / args.run / "answers" / f"{args.model}__{args.variant}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if path.exists():
        asked = {q["id"]: q["question"] for q in QUESTIONS}
        for record in map(json.loads, path.read_text().splitlines()):
            if "raw" in record:
                assert record["question"] == asked[record["id"]], f"{record['id']}: the question changed"
                done.add(record["id"])
    failed = []
    for item in QUESTIONS:
        if item["id"] in done or (args.ids and item["id"] not in args.ids):
            continue
        for attempt in (1, 2, 3):
            record = ask(args.model, item)
            if record["requests"]:
                offered = set(record["requests"][0]["tool_names"])
                assert ("what_if_proposal" in offered) == (args.variant == "C"), offered
                assert ("run_python" in offered) == (args.variant == "B"), offered
            record.update(variant=args.variant, attempt=attempt)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            if "raw" in record:
                break
            time.sleep(20 * attempt)
        if "raw" not in record:
            failed.append(item["id"])
        print(
            args.model,
            args.variant,
            item["id"],
            "held" if record.get("held") else "ok" if "raw" in record else "FAILED",
            record["seconds"],
            "s",
            [t["name"] for t in record.get("tools", [])],
            (record["failures"] or [""])[0][:200],
            flush=True,
        )

    if failed:
        raise SystemExit(f"no answer for {failed}")


if __name__ == "__main__":
    main()
