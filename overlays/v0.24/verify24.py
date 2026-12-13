"""Offline verification of the standalone review, including chain and endpoint decisions."""

import csv
import hashlib
import json
import math
from pathlib import Path

D = Path(__file__).resolve().parent
W = D.parents[1]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(n):
    return json.loads((D / n).read_bytes())


def check(ok, n):
    if not ok:
        raise ValueError(n)


def rows(n):
    with (D / n).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def chain(lines, reg):
    prev = "f7f3372a144cf2212e46dfe767550217995076c09103a8c47c6f3e7727fb1e00"
    sources = {
        k: rows(k) for k in ["Q24_COST_AND_CAPITAL_EFFICIENCY.csv", "Q24_MATCHED.csv"]
    }
    for i, b in enumerate(lines, 1):
        r = json.loads(b)
        check(
            (r["seq"], r["previous"], r["authority"], r["registration"])
            == (i, prev, 0, reg),
            "chain",
        )
        if "file" in r["detail"]:
            x = r["detail"]
            y = sources[x["file"]][x["index"]]
            check(
                y["model"] == r["model"]
                and sha(
                    json.dumps(
                        y, sort_keys=True, ensure_ascii=False, allow_nan=False
                    ).encode()
                )
                == x["digest"],
                "cell",
            )
        prev = sha(b)
    check(
        len(lines) == 317 and prev == read("Q24_VERIFICATION.json")["ledger_last"],
        "terminal",
    )
    return prev


def results():
    reg = sha((D / "Q24_PREREGISTRATION.json").read_bytes())
    check(
        reg == "9e75789cdabb3b5bcc657a2691565fa10115eb58877f274dcca500d0b2d5bc67",
        "preregistration",
    )
    chain((D / "Q24_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines(), reg)
    for n, c in [
        ("BRANCH_PR_DISPOSITION.csv", 317),
        ("Q24_PORTFOLIO_COMPARISONS.csv", 11),
        ("Q24_COST_AND_CAPITAL_EFFICIENCY.csv", 286),
        ("Q24_MATCHED.csv", 12),
    ]:
        check(len(rows(n)) == c, n)
    r = read("Q24_STATISTICAL_REVIEW.json")
    check(
        set(r)
        == {
            n
            for group in read("Q24_PREREGISTRATION.json")["families"].values()
            for n in group
        },
        "arms",
    )
    adj = 0
    for i, x in enumerate(
        sorted(r.values(), key=lambda x: x["blocks"]["14"]["endpoint"]["p"])
    ):
        adj = max(adj, min(1, (9 - i) * x["blocks"]["14"]["endpoint"]["p"]))
        check(math.isclose(adj, x["holm"]), "holm")
        income = x["kind"] == "income"
        conditions = [
            x["point"] >= x["minimum"],
            adj < 0.05,
            all(b["endpoint"]["lo"] > 0 for b in x["blocks"].values()),
            x["without_best_pp"] > 0
            if income
            else (
                x["mdd_increase_pp"] <= 1
                and all(b["annual_pp"]["lo"] > -1 for b in x["blocks"].values())
            ),
            all(
                x["stress"][k]["endpoint"] > 0
                and x["stress"][k]["annual_pp"] > (0 if income else -1)
                for k in ["40_0_0", "10_1_0"]
            ),
        ]
        check(
            all(conditions) == x["pass"]
            and [
                k
                for k, ok in zip(
                    ["effect", "holm", "interval", "retention", "robust"], conditions
                )
                if not ok
            ]
            == x["failed_gates"],
            "decision",
        )
    check(len(r) == 9 and not any(x["pass"] for x in r.values()), "results")
    m = read("MAIN_MERGE_RECEIPT.json")
    check(
        m["merge"] == "1d4637188517f76a8bbe99d76d88a3ef153ffb3d"
        and len(m["tags"]) == 6,
        "main",
    )
    for src in read("MEMORY_APPROVED.json")["sources"]:
        b = (D / src["name"]).read_bytes()
        check(
            sha(b) == src["sha256"]
            and hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
            == src["blob"],
            "memory",
        )
    check(
        all(x["status"] == "PASS" for x in read("LIFECYCLE_RECOVERY.json").values()),
        "restore",
    )
    check(
        not any(read("Q24_RESEARCH_CONTRACT.json")["authority"].values()), "authority"
    )


def main():
    manifest = read("SHA256.json")
    for n, h in manifest.items():
        p = (W / n).resolve()
        check(
            (p.parent == D or p in (W / "AGENTS.md", W / "qfos_memory.py"))
            and sha(p.read_bytes()) == h,
            n,
        )
        if p.suffix == ".py":
            compile(p.read_bytes(), n, "exec")
    results()
    print(
        "PASS", len(manifest), "hashes, 317 chained records, 9 decisions, authority 0"
    )


if __name__ == "__main__":
    main()
