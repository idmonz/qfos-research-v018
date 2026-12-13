"""Standard-library review of integrity, chain, coverage, and gates. No source data required."""

import csv
import hashlib
import json
import math
from pathlib import Path

D = Path(__file__).resolve().parent


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(n):
    return json.loads((D / n).read_bytes())


def check(v, n):
    if not v:
        raise ValueError(n)


def rows(n):
    with (D / n).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def verify_chain(lines):
    reg = sha((D / "ROLE_SPECIFIC_VALIDATION_CONTRACT.json").read_bytes())
    check(
        reg == "b296dfded0e1d918f43e0d864611503c3d3f6db338a5db8a13f6295eeddbafa1",
        "protocol",
    )
    prev = read("ROLE_SPECIFIC_VALIDATION_CONTRACT.json")["prior_tail"]
    for i, b in enumerate(lines, 1):
        x = json.loads(b)
        check(
            (x["seq"], x["previous"], x["registration"], x["authority"])
            == (i, prev, reg, 0),
            "chain",
        )
        prev = sha(b)
    check(
        len(lines) == 325 and prev == read("INDEPENDENT_ACCOUNTING.json")["tail"],
        "receipt",
    )


def results():
    verify_chain((D / "Q24S_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines())
    for f, n in [
        ("ALPHA_RETURN_MATRIX.csv", 12),
        ("CORRELATION_AND_TAIL_DEPENDENCE.csv", 66),
        ("COST_STRESS.csv", 152),
        ("PORTFOLIO_STACKING_COMPARISONS.csv", 38),
        ("MEMORY_STACK.csv", 50),
    ]:
        check(len(rows(f)) == n, f)
    for x in read("MEMORY_APPROVED.json")["sources"]:
        b = (D / x["name"]).read_bytes()
        check(
            sha(b) == x["sha256"]
            and hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
            == x["blob"],
            "memory",
        )
    for x in read("L_ATTRIBUTION.json").values():
        check(
            abs(
                sum(r[0] for r in x["shapley"].values())
                - x["added"]["Sharpe"]
                + x["base"]["Sharpe"]
            )
            < 1e-9,
            "bridge",
        )
    stats = read("PORTFOLIO_LEVEL_STATISTICAL_REVIEW.json")
    check(len(stats) == 36, "family")
    adj = 0
    for i, x in enumerate(sorted(stats.values(), key=lambda x: x["blocks"]["14"]["p"])):
        adj = max(adj, min(1, (36 - i) * x["blocks"]["14"]["p"]))
        check(math.isclose(adj, x["holm"]), "Holm")
        gates = [
            x["delta_SR"] >= 0.10,
            adj < 0.05,
            min(v["sr_ci"][0] for v in x["blocks"].values()) > 0,
            min(v["pp_ci"][0] for v in x["blocks"].values()) > -1,
            x["MDD_increase_pp"] <= 1,
            min(x["stress_delta_SR"].values()) > 0,
        ]
        check(
            all(gates) == x["pass"]
            and [
                k
                for k, ok in zip(
                    ["effect", "holm", "positive", "net_noninferior", "MDD", "stress"],
                    gates,
                )
                if not ok
            ]
            == x["failed_gates"],
            "decision",
        )
    folds = read("FOLD_AUDIT.json")["folds"]
    check(
        len(folds) == 21 and sum(x["id"].startswith("W") for x in folds) == 6, "folds"
    )
    for r in read("FOLD_TRACE.json"):
        for a, b in r["train"]:
            for c, d in r["test"]:
                check(
                    (
                        b + 2 <= c
                        if r["id"].startswith("W")
                        else b + 98 <= c or d + 98 <= a
                    ),
                    "overlap",
                )
    check(
        not any(read("ROLE_SPECIFIC_VALIDATION_CONTRACT.json")["authority"].values()),
        "authority",
    )


def main():
    m = read("SHA256.json")
    for n, h in m.items():
        p = (D / n).resolve()
        check(p.parent == D and sha(p.read_bytes()) == h, n)
        if p.suffix == ".py":
            compile(p.read_bytes(), n, "exec")
    results()
    print("PASS", len(m), "hashes, 325 linked rows, 36 decisions")


if __name__ == "__main__":
    main()
