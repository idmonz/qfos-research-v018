"""Isolated Q24 replay in a fresh sibling, leaving the release untouched."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
SCRIPTS = ["portfolio24.py", "audit24.py", "stats24.py", "Q24_PREREGISTRATION.json"]
ARTIFACTS = [
    "Q24_PORTFOLIO_COMPARISONS.csv",
    "Q24_EXPOSURES.json",
    "Q24_MATCHED.csv",
    "Q24_COST_AND_CAPITAL_EFFICIENCY.csv",
    "Q24_STATISTICAL_REVIEW.json",
    "Q24_LOCAL_TRIAL_LEDGER.jsonl",
    "Q24_VERIFICATION.json",
    "internal/portfolio.npz",
    "internal/paired.csv",
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    with tempfile.TemporaryDirectory(prefix="q24_replay_", dir=D.parent) as td:
        d = Path(td).resolve()
        if d.parent != D.parent or not d.name.startswith("q24_replay_"):
            raise ValueError("replay location")
        for n in SCRIPTS:
            (d / n).write_bytes((D / n).read_bytes())
        for n in SCRIPTS[:2]:
            subprocess.run([sys.executable, "-B", n], cwd=d, check=True)
        private = json.loads((D / "Q24_VERIFICATION.json").read_bytes())["local"]
        checks = {}
        for n in ARTIFACTS:
            reference = (
                private[Path(n).name] if n.startswith("internal/") else sha(D / n)
            )
            checks[n] = sha(d / n)
            if checks[n] != reference:
                raise ValueError("drift " + n)
        print(json.dumps(checks, sort_keys=True))


if __name__ == "__main__":
    main()
