"""Host side of variant B: run the jobs that Sofia (inside Docker) puts into a folder.

The backend container gets no access to Docker itself. Usage:
    python3 broker.py <exchange folder>
Stop with Ctrl+C.
"""

import json
import sys
import time
from pathlib import Path

from sandbox import run_code


def serve_once(exchange: Path) -> int:
    served = 0
    for request in sorted(exchange.glob("*.request.json")):
        job_id = request.name.removesuffix(".request.json")
        claimed = exchange / f"{job_id}.running"
        try:
            request.rename(claimed)  # several brokers may watch one folder
        except FileNotFoundError:
            continue
        job = json.loads(claimed.read_text(encoding="utf-8"))
        result = run_code(job["code"], job["data"])
        partial = exchange / f"{job_id}.partial"
        partial.write_text(json.dumps(result), encoding="utf-8")
        partial.rename(exchange / f"{job_id}.result.json")
        claimed.rename(exchange / f"{job_id}.done")
        served += 1
    return served


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    while True:
        if not serve_once(folder):
            time.sleep(0.2)
