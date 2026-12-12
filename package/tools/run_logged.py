"""Run one reproducibility command and preserve all process evidence."""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(name, *args):
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    evidence = logs / f"{name}.command.json"
    with evidence.open("x", encoding="utf-8") as receipt:
        env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1",
                            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
        details = {"command": ["python", *args], "started_utc": datetime.now(timezone.utc).isoformat(),
                   "stdout": f"logs/{name}.stdout", "stderr": f"logs/{name}.stderr"}
        with (logs / f"{name}.stdout").open("xb") as stdout, (logs / f"{name}.stderr").open("xb") as stderr:
            result = subprocess.run([sys.executable, *args], cwd=ROOT, env=env, stdout=stdout, stderr=stderr)
        details.update(exit_code=result.returncode, ended_utc=datetime.now(timezone.utc).isoformat())
        json.dump(details, receipt, indent=2)
        receipt.write("\n")
    print(f"{name}: exit {result.returncode}", flush=True)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
