"""Run model-written Python in a throwaway container: no network, read-only, limited.

Experiment only (variant B); nothing here belongs to the product. The image is FinRadar's
backend image because it already has numpy; the empty tmpfs over ``/app`` hides the
FinRadar source, so the code cannot read or import the calculation it has to reproduce.
"""

import json
import subprocess
import tempfile
import uuid
from pathlib import Path

IMAGE = "finradar-backend:latest"
TIMEOUT_SECONDS = 30
OUTPUT_LIMIT = 4000


def docker_command(name: str, work: Path) -> list[str]:
    return [
        "docker", "run", "--rm", "--name", name,
        "--network", "none", "--read-only", "--tmpfs", "/tmp:size=64m", "--tmpfs", "/app",
        "--memory", "512m", "--memory-swap", "512m", "--cpus", "1", "--pids-limit", "64",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "-v", f"{work}:/work:ro", "-w", "/work", IMAGE,
        "timeout", str(TIMEOUT_SECONDS), "python", "-I", "/work/main.py",
    ]  # fmt: skip


def run_code(code: str, data: dict) -> dict:
    """Execute ``code`` next to ``calculation.json`` and return what it printed."""
    name = f"sofia-code-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder).resolve()
        work.chmod(0o755)
        (work / "main.py").write_text(code, encoding="utf-8")
        (work / "calculation.json").write_text(json.dumps(data), encoding="utf-8")
        try:
            done = subprocess.run(
                docker_command(name, work),
                capture_output=True,
                text=True,
                errors="replace",
                timeout=TIMEOUT_SECONDS + 30,
            )
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            return {"exit_code": None, "timed_out": True, "stdout": "", "stderr": ""}
    return {
        "exit_code": done.returncode,
        "timed_out": done.returncode == 124,
        "stdout": done.stdout[:OUTPUT_LIMIT],
        "stderr": done.stderr[-OUTPUT_LIMIT:],
    }
