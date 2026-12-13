from sources import *
from decimal import Decimal as Dd


def trace(bars, w, capital, fee, slip, opex):
    dates = bars.timestamp.to_list()
    p = bars.open.to_numpy(float)
    cash = float(capital)
    q = 0.0
    external = 0.0
    rows = []
    for i, (dt, px, wt) in enumerate(zip(dates, p, w, strict=True)):
        j = min(i + 1, len(dates) - 1)
        wt = float(wt)
        want = wt * (cash + q * px) - q * px
        mult = 1 + np.sign(want) * slip / 1e4
        per = abs(mult - 1) + mult * fee / 1e4
        trade = want / (1 + np.sign(want) * wt * per)
        cost = abs(trade) * mult * fee / 1e4
        impact = abs(trade) * slip / 1e4
        cash -= trade + cost + impact
        q += trade / px
        charge = opex if i == j or dt.month != dates[j].month else 0
        external += charge
        nav = cash + q * p[j] - external
        check(nav > 0 and min(q, cash) > -1e-8, "spot")
        rows.append([nav, q, cash, cost, impact, abs(trade), wt, charge, external])
    check(abs(q) < 1e-9, "not flat")
    return np.array(rows)


def execute():
    verify()
    sys.path.insert(0, str(U / "quant123"))
    import src.research.qfos3_economic_replay.exposure_followup as a

    c = specification(2)
    h = source_arm(2)
    prefix = "research/qfos3_economic_replay/"
    prev = json.loads(blob("quant", h, prefix + "preregistration.json"))
    receipts = json.loads(blob("quant", h, prefix + "sources.json"))
    check(sha(pine / "Acceleration Shifts.ps") == a.PINE_SHA, "pine")
    checks = {}
    results = {}
    hours = {}
    for sym in c["symbols"]:
        f = a.load_market(
            sym, prev["market"], {x["key"]: x for x in receipts["sources"]}, spot
        )

        def select(period):
            i, j = a.index_slice(
                f, c[period + "_start_utc"], c[period + "_last_open_utc"]
            )
            close = f.close.iloc[:j].reset_index(drop=True)
            v = a.pine_state(close)
            a.check_pine_state(close.to_numpy(), v)
            return f.iloc[i : j + 1], np.r_[(v[i - 2 : j - 2] == 1).astype(float), 0.0]

        _, cal = select("calibration")
        bars, y = select("evaluation")
        past = Dd(int(cal.sum())) / (len(cal) - 1)
        check(len(y) == 731, "days")
        hours[sym] = dict(past=float(past), held=int(y.sum()), paths={})
        results[sym + "_dates"] = bars.timestamp.to_numpy(
            dtype="datetime64[ms]"
        ).astype("int64")
        results[sym + "_open"] = bars.open.to_numpy()
        for fee, slip in c["cost_scenarios_bps"]:
            fname = f"{sym}-ACCEL_SHIFTS_PINE_DEFAULT-{fee + slip}BP.json"
            ref = load(
                W
                / ".worktrees/qfos3-economic-replay/artifacts/qfos3_exposure/run02"
                / fname
            )
            for name, w in [
                ("candidate", y),
                ("past_match", a.make_weight_path(past, len(y))),
            ]:
                key = f"{sym}_{fee}_{name}"
                original = a.spot_book(bars, w, 1000, fee, slip, 5)
                check(original == ref[name], "source replay " + key)
                path = trace(bars, w, 1000, fee, slip, 5)
                check(
                    abs(path[-1, 0] - original["ending_nav_usdt"]) < 1e-7, "spot cash"
                )
                checks[key] = dict(
                    match=True,
                    nav=original["nav_sha256"],
                    error=abs(path[-1, 0] - original["ending_nav_usdt"]),
                )
                for cap in [1000, 10000]:
                    for op in [0, 5, 10]:
                        b = trace(bars, w, cap, fee, slip, op)
                        test = a.spot_book(bars, w, cap, fee, slip, op)
                        check(
                            abs(b[-1, 0] - test["ending_nav_usdt"]) < 1e-7
                            and abs(b[:, 3].sum() - test["fees_usdt"]) < 1e-7,
                            "scenario",
                        )
                        results[f"{key}_{cap}_{op}"] = b
    np.savez_compressed(private / "U03A.npz", **results)
    save(private / "U03A_audit.json", dict(status="PASS", details=hours, paths=checks))
    print("Accel OK", len(checks))


if __name__ == "__main__":
    execute()
