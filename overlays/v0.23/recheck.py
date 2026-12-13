"""Cold reproduction with no output or state reuse. Needs authorized pre-existing Q22 data."""

from pathlib import Path
import tempfile, os, sys, subprocess, shutil, json, hashlib

D = Path(__file__).resolve().parent


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    with tempfile.TemporaryDirectory(dir=D.parent, prefix="q23-audit-") as temp:
        root = Path(temp)
        if os.name == "nt":
            user = subprocess.check_output(["whoami"], text=True).strip()
            subprocess.run(
                [
                    "icacls",
                    temp,
                    "/inheritance:r",
                    "/grant:r",
                    user + ":(OI)(CI)F",
                    "*S-1-5-18:(OI)(CI)F",
                ],
                capture_output=True,
                check=True,
            )
        for p in ["experiment.py", "independent.py", "Q23_PREREGISTRATION.json"]:
            shutil.copyfile(D / p, root / p)
        for n in ["experiment.py", "independent.py"]:
            subprocess.run([sys.executable, "-B", n], cwd=root, check=True)
        outputs = [
            "internal/books.npz",
            "internal/pairs.csv",
            "Q23_LOCAL_TRIAL_LEDGER.jsonl",
            "Q23_STATS.json",
            "Q23_VERIFICATION.json",
            "Q23_ATTRIBUTION.json",
            "Q23_PORTFOLIO_COMPARISONS.csv",
            "Q23_COST_AND_CAPITAL_EFFICIENCY.csv",
            "Q23_MATCHED_CONTROLS.csv",
        ]
        checks = {p: sha(root / p) == sha(D / p) for p in outputs}
        if not all(checks.values()):
            raise ValueError(checks)
        print("byte matched", len(checks))
        (D / "internal/recheck.json").write_text(json.dumps(checks))


if __name__ == "__main__":
    main()
