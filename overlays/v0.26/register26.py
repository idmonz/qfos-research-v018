"""Append-only evidence classifications and outcome ledger."""

from common26 import D, U, REG, r, read, sha, emit, table, put, csv, b, canon, check
from collections import Counter


def rows(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def main():
    old = {
        x["model"]: x
        for n in ("ECONOMIC_RESULTS.csv", "M3_CONDITIONAL.csv")
        for x in rows(U / n)
    }
    desc = dict(
        PINE="semantic proxy only. Cost reversal, no TV parity",
        PREMIUM="one-sided premium. Fee reversal",
        FLOW="taker bars negative before costs",
        GRID="marketable inventory adjustment underperforms passive. No resting grid inference",
        BASIS="positive below minimum, venue contribution 0.42",
        VOL="ES benefit mostly resize. Income noninferiority failed",
        CASH="delayed yield proxy. Product, haircut and joint match unverified",
        M3FLOW="future-conditioned BBO proxy loss",
        MM="conditional crossing proxy loss, unknown queue",
        OPTIONS="historical instrument chain unavailable",
    )
    out = []
    for k, a in read(U / "Q25_STATISTICS.json").items():
        x = old.get(a.get("book"))
        if k in ["VOL", "CASH"]:
            x = old[k]
        gross = float(x["net_USDT"]) + float(x["fee"]) if x else None
        net = float(x["net_USDT"]) if x else None
        interval = a.get("blocks", {}).get("14", {})
        bounds = interval.get("ci")
        out.append(
            dict(
                model="Q25_STATE_" + k,
                official=a["status"],
                gross_usdt=gross,
                net_usdt=net,
                cost_dominance="reversal"
                if x and gross > 0 > net
                else "no reversal"
                if x
                else "unknown",
                effect=a.get("point"),
                minimum=a.get("minimum"),
                metric="relative ES reduction"
                if k == "VOL"
                else "annual pp per gross"
                if k == "CASH"
                else "annual pp",
                direction="negative"
                if bounds and bounds[1] < 0
                else "positive"
                if bounds and bounds[0] > 0
                else "unknown",
                planning_mde14=interval.get("mde80"),
                power="unknown"
                if not x
                else "limited"
                if interval["mde80"] > a["minimum"]
                else "planning sensitivity only",
                fidelity=desc[k],
                execution="no private fills",
                prospective_days=0,
                formal=0,
                authority=0,
            )
        )
    table("Q25_STATES.csv", out)
    lines = []

    def add(kind, k, x):
        prev = b.digest(lines[-1]) if lines else r["previous"]
        lines.append(
            canon(
                dict(
                    seq=444 + len(lines),
                    kind=kind,
                    model=k,
                    result=x,
                    previous=prev,
                    registration=REG,
                    authority=0,
                )
            )
        )

    for k, v in read(D / "STATS26.json").items():
        add("primary", k, v)
    reg = []
    for n, kind in [
        ("RESULTS.csv", "account"),
        ("MATCH.csv", "comparison"),
        ("SCALE.csv", "friction"),
        ("LEG_RISK.csv", "leg_scenario"),
        ("CAPITAL.csv", "capital_stress"),
    ]:
        for row in rows(D / n):
            name = row.get("model", row.get("candidate", row.get("book", "GATE")))
            add(kind, name, row)
            if kind == "account":
                add("double_fee", name, row["double_net"])
                reg.append(
                    dict(
                        model="Q26_" + name,
                        original=name,
                        source=n,
                        sha256=sha(D / n),
                        authority=0,
                        **{k: v for k, v in row.items() if k != "model"},
                    )
                )
    table("Q26_MEMORY.csv", reg)
    for k, msg in [
        ("ABSORB", "passive range on priced observations only"),
        ("OPTIONS", "current snapshots only. No historical settlement hedge series"),
        ("CASH", "no account entitlement or collateral proof"),
        ("GRID", "no historical queue or grid orders"),
        ("CM", "July archive 404. June 30 funding gap. Earlier endpoint locked"),
        ("syntax", "future import corrected before execution"),
    ]:
        add("diagnostic_or_blocked", k, msg)
    check(
        r["previous"]
        == b.digest((U / "Q25_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()[-1]),
        "tail",
    )
    put("Q26_LOCAL_TRIAL_LEDGER.jsonl", b"\n".join(lines) + b"\n")
    import json

    emit(
        "LEDGER_END.json",
        dict(
            rows=len(lines),
            last_seq=443 + len(lines),
            tail=b.digest(lines[-1]),
            kinds=Counter(json.loads(x)["kind"] for x in lines),
        ),
    )


if __name__ == "__main__":
    main()
