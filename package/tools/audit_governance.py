"""Cross-check the archived historical tests with scoped comparisons."""

import csv
import gzip
import json
import sys
from pathlib import Path

import arch
import numpy as np
from arch.bootstrap import SPA

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
from evidence_v11 import stepdown


def read(path):
    return json.loads(path.read_bytes())


def archived_scope():
    folder = ROOT / "results/C7_full"
    with gzip.open(folder / "10bp_lag0.json.gz", "rt", encoding="utf-8") as file:
        ledger = json.load(file)["ledger"]
    with (ROOT / "experiments/C7_R1/actual_matched_primary.csv").open(newline="") as reference:
        archived = list(csv.DictReader(reference))
    difference = np.column_stack([
        np.array(ledger[r["comparison"] + "_risk_test"])[:, 1] -
        np.array(ledger[r["comparison"] + "_risk_base"])[:, 1] for r in archived])
    local = stepdown(difference)
    rows = []
    for i, r in enumerate(archived):
        p_value = float(r["primary_family_stepdown_p"])
        interval = [float(r[c]) for c in ("simultaneous_ci95_low", "simultaneous_ci95_high")]
        rows.append({"comparison": r["comparison"], "local_stepdown_p": local["p_stepdown"][i],
                     "archived_stepdown_p": p_value, "local_ci95": local["simultaneous95_pct"][i],
                     "archived_ci95": interval, "abs_p_difference": abs(local["p_stepdown"][i]-p_value)})
    return {"n": local["n"], "comparisons": rows, "block_days": local["block"], "reps": local["reps"],
            "python_seed": local["seed"], "note": "Same seven contrasts, Python RNG and bootstrap draws differ."}


def audit():
    folder = ROOT / "results/C8_loao"
    governance = read(folder / "governance.json")
    archive = read(ROOT / "experiments/C8_v12/evidence.json")["governance"]
    with gzip.open(folder / "ALL.json.gz", "rt", encoding="utf-8") as file:
        daily = json.load(file)
    names = governance["names"]
    panel = np.column_stack([np.array(daily[name])[:, 1] for name in names])
    checks = []
    for reported in governance["spa"]:
        i = reported["benchmark"]
        others = [j for j in range(len(names)) if j != i]
        external = SPA(-panel[:, i], -panel[:, others], block_size=14, reps=1500,
                       bootstrap="stationary", studentize=True, seed=12012026)
        external.compute()
        p = {name: float(value) for name, value in external.pvalues.items()}
        if set(p) != {"lower", "consistent", "upper"} or not all(0 <= value <= 1 for value in p.values()):
            raise ValueError("external SPA coverage")
        if not p["lower"] <= p["consistent"] <= p["upper"]:
            raise ValueError("external SPA p-value ordering")
        checks.append({"benchmark": names[i], "python": reported["pvalues"], "arch": p,
                       "remote": {k: archive["spa"][names[i]][k] for k in p},
                       "python_arch_abs_deltas": {k: abs(p[k]-reported["pvalues"][k]) for k in p}})
    return {"status": "PASS", "authority": 0, "c7_primary_family": archived_scope(), "c8": {
        "observations": len(panel), "candidates": len(names), "arch_version": arch.__version__,
        "seed": 12012026, "block_days": 14, "reps": 1500,
        "method": "Negative net daily returns as losses, stationary bootstrap. Local SPA uses bootstrap SD "
                  "and finite-sample plus-one p-values. arch defaults to non-nested long-run variance "
                  "estimation, with its own draws, recentering and empirical p-values.",
        "spa": checks, "dsr": governance["dsr"], "archived_dsr": archive["dsr"],
        "pbo": [{"blocks": r["blocks"], "splits": r["splits"], "pbo": r["pbo"],
                 "archived_pbo": ref["value"]} for r, ref in zip(governance["pbo"], archive["pbo"])],
        "global_complete": False}}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
