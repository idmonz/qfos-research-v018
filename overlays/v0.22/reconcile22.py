"""Additional arithmetic checks only. No selection, tuning or new endpoints."""

from boot import *
from sources import source_arm
from math import fsum


def main():
    checked()
    records = {}
    for name in [
        "EQ1.npz",
        "EQ2.npz",
        "U08V.npz",
        "U03A.npz",
        "paired_returns.csv",
        "U05_books.json",
        "U03B_books.json",
        "EQ1_inventory.npy",
        "EQ2_inventory.npy",
        "U08V_inventory.npy",
    ]:
        p = private / name
        records["internal/" + name] = dict(sha256=sha(p), bytes=p.stat().st_size)
    for k, z in load("Q22_ACCOUNTING_PARITY.json")["models"].items():
        check(records[z["file"]]["sha256"] == z["sha256"], k)
    save("Q22_BASELINE_LEDGER.json", records)
    src = blob("quant", source_arm(2), "research/qfos3_exposure_followup/OUTCOMES.json")
    prior = {}
    for tr in json.loads(src)["trials"]:
        if "ACCEL_SHIFTS_PINE_DEFAULT" in tr["id"]:
            check(
                tr
                == load(
                    W
                    / ".worktrees/qfos3-economic-replay/artifacts/qfos3_exposure/run02"
                    / (tr["id"] + ".json")
                ),
                "trial",
            )
            prior[tr["id"]] = dict(
                past=tr["past_match_comparison"],
                retrospective_only=tr["attribution_comparison"],
            )
    check(len(prior) == 4, "trials")
    stress = {}
    for uid in ["U05", "U03B"]:
        for n, book in load(private / (uid + "_books.json")).items():
            charges = {r["at"][:10] for r in book["events"] if r["kind"] == "OPEX"}
            check(len(charges) == 36, "months")
            counts = np.cumsum([r["at"][:10] in charges for r in book["daily"]])
            for rate in [0, 5, 10]:
                change = counts * (5 - rate)
                balance = np.array([float(r["cash"]) for r in book["daily"]]) + change
                nav = float(book["daily"][-1]["nav"]) + change[-1]
                stress[uid + "." + n + "." + str(rate)] = dict(
                    negative_close_cash_days=int((balance < 0).sum()),
                    mechanical_end_nav=nav,
                    monthly=rate,
                )
    with (private / "paired_returns.csv").open() as f:
        lines = list(csv.DictReader(f))
    results = load("Q22_STATISTICAL_REVIEW.json")["study"]
    out = {}
    ps = []
    for k, v in results.items():
        rows = [l for l in lines if l["arm"] == k]
        days = [l["date"] for l in rows]
        check(
            days == sorted(set(days))
            and len(days) == (731 if "." in k else 1065 if k == "U08V" else 1096),
            "dates",
        )
        check(
            np.all(np.diff(np.array(days, dtype="datetime64[D]")).astype(int) == 1),
            "gaps",
        )
        d = [float(l["net"]) - float(l["control"]) for l in rows]
        annual = fsum(d) * 36500 / len(d)
        check(abs(annual - v["annual_paired_pp"]) < 1e-9, "mean")
        p = v["block"]["14"]["p"]
        ps.append(p)
        out[k] = dict(n=len(days), annual_pp=annual, p=p)
    for k, v in out.items():
        v["holm"] = min(
            1, max(x * (5 - i) for i, x in enumerate(sorted(ps)) if x <= v["p"])
        )
        check(abs(v["holm"] - results[k]["holm"]) < 1e-12, "Holm")
    save(
        "Q22_RECONCILIATION.json",
        dict(
            paired=out,
            followup_SHA256=digest(src),
            exact_original_matches=prior,
            fixed_fill_opex=stress,
            limit="fixed fills and daily close cash only, no resizing or intra-day feasibility. Negative cash is infeasible. No new return trial.",
        ),
    )
    print(
        "paired calendars and Holm",
        len(out),
        "prior trials",
        len(prior),
        "mechanical diagnostics",
        len(stress),
    )


if __name__ == "__main__":
    main()
