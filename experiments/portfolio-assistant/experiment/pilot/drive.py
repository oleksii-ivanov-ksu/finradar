"""Host side of a pilot run: sandbox broker plus one container per model.

    python3 drive.py <run name> [--models opus haiku ...] [--variants A C B] [--ids Q01 ...]
    python3 drive.py <run name> --score    # score the answers and write the summary
    python3 drive.py <run name> --stability  # judge a sample three times over

Set GATEWAY_KEY in the environment before live generation or scoring.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.append(str(HERE.parent / "code_variant"))
from broker import serve_once  # noqa: E402


def gateway_key() -> str:
    return os.environ["GATEWAY_KEY"]


def environment(exchange: str) -> dict:
    return dict(os.environ, GATEWAY_KEY=gateway_key(), EXCHANGE=exchange)


def fingerprints(suffix: str) -> dict:
    """Hashes of everything that shapes an answer; a run cannot be resumed after a change."""
    finradar = Path(os.environ["FINRADAR"]).resolve()
    files = [HERE / n for n in ("common.py", "models.py", "run_sofia.py", "in_backend.sh")]
    files += [HERE / f"{n}{suffix}.json" for n in ("questions", "states", "references")]
    variant = HERE.parent / "code_variant"
    files += [p for p in variant.iterdir() if p.suffix in {".py", ".md"} or p.name == "Dockerfile"]
    for folder in ("backend/apps/assistant", "packages/finradar_core/finradar_core"):
        files += [p for p in (finradar / folder).rglob("*.py") if "tests" not in p.parts]
    return {
        os.path.relpath(p, HERE.parents[3]): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(files)
    }


def manifest(run: Path, suffix: str, models: list, variants: list, ids: list) -> None:
    path = run / "manifest.json"
    current = fingerprints(suffix)
    old = json.loads(path.read_text()) if path.exists() else None
    if old and old["files"] != current:
        changed = sorted(k for k in {*old["files"], *current} if old["files"].get(k) != current.get(k))
        raise SystemExit(f"these files changed since the run started: {changed}")
    merged = {
        key: sorted({*(old[key] if old else []), *value})
        for key, value in (("models", models), ("variants", variants), ("ids", ids))
    }
    path.write_text(json.dumps({**merged, "files": current}, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--models", nargs="+", default=["opus", "haiku", "luna", "gemini"])
    parser.add_argument("--variants", nargs="+", default=["A", "C", "B"])
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--score", action="store_true")
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument("--stability", action="store_true")
    parser.add_argument("--set", choices=["pilot", "main"], default="pilot")
    parser.add_argument("--budget", type=float, help="wall-clock seconds per answer (default: the product's 25)")
    args = parser.parse_args()
    if not args.run.replace("-", "").replace("_", "").isalnum():
        raise SystemExit("Use a new alphanumeric run name with optional hyphens or underscores")
    if args.run in {"main-1", "main-long"} or args.run.startswith(("pilot-", "smoke")):
        raise SystemExit("Choose a fresh run name, archive runs are read-only")
    if not all(x.isalnum() for x in [*args.models, *args.variants, *(args.ids or [])]):
        raise SystemExit("Expected alphanumeric model, variant and question IDs")
    if not os.environ.get("RESEARCH") or not os.environ.get("FINRADAR"):
        raise SystemExit("Set RESEARCH and FINRADAR for live runs. For offline use, run verify.py.")
    os.environ["QUESTION_SET"] = args.set
    if args.score:
        suffix = "_main" if args.set == "main" else ""
        run = HERE.parents[1] / "results" / args.set / args.run
        if json.loads((run / "manifest.json").read_text())["files"] != fingerprints(suffix):
            raise SystemExit("the questions, references or code changed since the answers were made")
        subprocess.run(
            [str(HERE / "in_backend.sh"), "python", "/exp/pilot/score.py", "--run", args.run]
            + (["--allow-missing"] if args.allow_missing else []),
            env=environment(tempfile.gettempdir()),
            check=True,
        )
        subprocess.run([sys.executable, "-I", str(HERE / "summarize.py"), args.run], check=True)
        return
    if args.stability:
        subprocess.run(
            [str(HERE / "in_backend.sh"), "python", "/exp/pilot/stability.py", "--run", args.run],
            env=environment(tempfile.gettempdir()),
            check=True,
        )
        return
    exchange = tempfile.mkdtemp(prefix="sofia-exchange-")
    os.chmod(exchange, 0o777)
    env = environment(exchange)
    logs = HERE.parents[1] / "results" / args.set / args.run / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    suffix = "_main" if args.set == "main" else ""
    ids = args.ids or [q["id"] for q in json.loads((HERE / f"questions{suffix}.json").read_text())]
    manifest(logs.parent, suffix, args.models, args.variants, ids)
    if args.budget:
        (logs.parent / "budget.txt").write_text(f"{args.budget:g} seconds, 10 requests, 12 tool executions per answer\n")
    done = threading.Event()

    def broker() -> None:
        while not done.is_set():
            if not serve_once(Path(exchange)):
                time.sleep(0.2)

    workers = [threading.Thread(target=broker) for _ in range(4)]
    for worker in workers:
        worker.start()

    def model_run(model: str) -> int:
        ids = f" --ids {' '.join(args.ids)}" if args.ids else ""
        steps = "; ".join(
            f"python /exp/pilot/run_sofia.py --run {args.run} --model {model} --variant {v}{ids} || rc=1"
            for v in args.variants
        )
        if args.budget:
            steps = steps.replace("run_sofia.py", "run_sofia_long.py")
            steps = steps.replace("python /exp", f"WALL_CLOCK_SECONDS={args.budget:g} python /exp")
        script = f"rc=0; {steps}; exit $rc"
        with (logs / f"{model}.log").open("a") as log:
            return subprocess.run(
                [str(HERE / "in_backend.sh"), "sh", "-c", script], env=env, stdout=log, stderr=log
            ).returncode

    codes: dict[str, int] = {}
    runners = [
        threading.Thread(target=lambda m=m: codes.update({m: model_run(m)})) for m in args.models
    ]
    try:
        for runner in runners:
            runner.start()
        for runner in runners:
            runner.join()
    finally:
        done.set()
        for worker in workers:
            worker.join()
    print("exit codes", codes, flush=True)
    if any(codes.get(m) != 0 for m in args.models):
        raise SystemExit("the run is incomplete: see the logs, then start it again")


if __name__ == "__main__":
    main()
