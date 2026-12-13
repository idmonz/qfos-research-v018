from sources import *
from account import run, risk
from scipy.stats import norm
import pandas as pd


def dates(ts):
    return ts.astype("datetime64[ms]").astype("datetime64[D]").astype(str)


def corr(x, y):
    return np.corrcoef(x, y)[0, 1] if x.std() * y.std() > 1e-20 else None


def sample(nav, capital, dt, btc, gross, net, fee, slip, fund, ops, turn):
    p = np.r_[capital, nav]
    r = np.diff(p) / p[:-1]
    check(np.all(np.isfinite(r)) and min(p) > 0 and len(dt) == len(nav), "sample")
    m = dict(
        days=len(r),
        start=dt[0],
        end=dt[-1],
        capital=capital,
        final=nav[-1],
        net_profit=nav[-1] - capital,
        CAGR_pct=100 * ((nav[-1] / capital) ** (365 / len(r)) - 1),
        Sharpe=np.sqrt(365) * r.mean() / r.std(ddof=1),
        Sortino=np.sqrt(365) * r.mean() / np.sqrt(np.mean(np.minimum(r, 0) ** 2)),
        vol_pct=r.std(ddof=1) * 100 * np.sqrt(365),
        MDD_pct=100 * (1 - p / np.maximum.accumulate(p)).max(),
        ES05_loss_pct=-np.mean(np.sort(r)[: int(np.ceil(0.05 * len(r)))]) * 100,
        annual_turnover=turn * 365 / len(r),
        gross=gross.mean(),
        net=net.mean(),
        idle_proxy=1 - gross.mean(),
        btc_beta=np.cov(r, btc)[0, 1] / np.var(btc, ddof=1),
        fee=fee,
        slippage=slip,
        funding=fund,
        opex=ops,
    )
    return m, r, dt


def perp(a, capital, ts, o):
    return sample(
        a[:, 0],
        capital,
        dates(ts[:-1]),
        np.diff(o[:, 0]) / o[:-1, 0],
        a[:, 6],
        a[:, 21],
        a[:, 4:6].sum(),
        a[:, 18].sum(),
        a[:, 3].sum(),
        a[:, 17].sum(),
        a[:, 8].sum(),
    )


def boot(d, L):
    rng = np.random.default_rng(22001213 + L)
    n = len(d)
    k = n // L
    rem = n % L
    cs = np.r_[0.0, np.cumsum(np.r_[d, d[:L]])]
    draw = []
    for i in range(0, 19999, 500):
        ix = rng.integers(n, size=(min(500, 19999 - i), k + 1))
        v = (cs[ix[:, :k] + L] - cs[ix[:, :k]]).sum(1)
        draw.extend((v + cs[ix[:, -1] + rem] - cs[ix[:, -1]]) / n)
    v = np.array(draw)
    lo, hi = np.quantile(v, [0.025, 0.975])
    se = v.std(ddof=1)
    z = norm.ppf(0.995)
    return dict(
        lo_pp=lo * 36500,
        hi_pp=hi * 36500,
        p=(1 + int((abs(v - d.mean()) >= abs(d.mean())).sum())) / 20000,
        se_pp=se * 36500,
        MDE80_pp=(z + norm.ppf(0.8)) * se * 36500,
        power_0_5pp=norm.sf(z - 0.005 / 365 / se) + norm.cdf(-z - 0.005 / 365 / se)
        if se
        else None,
    )


def stats(a, b):
    m, x, t = a
    ref, y, s = b
    check(np.array_equal(t, s), "paired time")
    d = x - y
    monthly = {
        v: float(d[np.char.startswith(t, v)].sum() * 100)
        for v in sorted(set(z[:7] for z in t))
    }
    high = max(monthly, key=monthly.get)
    keep = ~np.char.startswith(t, high)
    z = np.std(y, ddof=1)
    tail = y <= np.quantile(y, 0.05)
    return dict(
        corr=corr(x, y),
        tail_corr=corr(x[tail], y[tail]),
        marginal_vol_pp=100 * np.sqrt(365) * np.cov(y, d)[0, 1] / z,
        vol_change_pp=m["vol_pct"] - ref["vol_pct"],
        annual_paired_pp=36500 * d.mean(),
        delta_CAGR_pp=m["CAGR_pct"] - ref["CAGR_pct"],
        monthly_paired_sum_pp=monthly,
        best_month=high,
        leave_best_annual_pp=d[keep].mean() * 36500,
        best_day_pp=d.max() * 100,
        block={str(L): boot(d, L) for L in (7, 14, 28)},
    )


def audit_spot(b):
    cash = 1000
    held = {k: 0.0 for k in b["daily"][0]["holdings"]}
    events = iter(b["events"])
    e = next(events, None)
    worst = 0.0
    total = 0.0
    turn = 0.0
    prev = 1000
    charge = 0
    for d in b["daily"]:
        while e and e["at"][:10] == d["at"][:10]:
            if e["kind"] == "OPEX":
                cash -= float(e["amount"])
                charge += float(e["amount"])
            else:
                qty = float(e["quantity"]) * int(e["side"])
                cash -= qty * float(e["fill_proxy"]) + float(e["fee_exact"])
                held[e["symbol"]] += qty
                turn += abs(qty * e["reference"]) / prev
            worst = max(worst, abs(cash - float(e["cash_after"])))
            e = next(events, None)
        value = cash + sum(q * d["close"][k] for k, q in held.items())
        worst = max(
            worst,
            abs(value - d["nav"]),
            abs(cash - float(d["cash"])),
            max(abs(held[k] - float(v)) for k, v in d["holdings"].items()),
        )
        prev = d["nav"]
    check(
        e is None and worst < 1e-7 and charge == 180,
        "spot reconciliation " + str(worst),
    )
    return worst, turn, charge


def native_view(b):
    y = b["daily"]
    t = b["trades"]
    err, turn, charge = audit_spot(b)
    btc = np.array([d["close"]["BTCUSDT"] for d in y])
    g = np.array([d["exposure"] for d in y])
    nav = np.array([d["nav"] for d in y])
    return sample(
        nav,
        1000,
        np.array([d["at"][:10] for d in y]),
        np.r_[0, np.diff(btc) / btc[:-1]],
        g,
        g,
        sum(x["fee"] for x in t),
        sum(x["execution_cost"] for x in t),
        0,
        charge,
        turn,
    ), err


def prepare():
    reg = load("Q22_PREREGISTRATION.json")
    check(
        sha("Q22_PREREGISTRATION.json")
        == (D / "Q22_PREREGISTRATION.sha256").read_text().split()[0],
        "registration",
    )
    check(
        reg["arms"][0]["source_hashes"]
        == [
            sha("Q22_SOURCE_LOCK.json"),
            sha("STRATEGY_SOURCE_LOCK.json"),
            sha("account.py"),
        ],
        "pin",
    )
    check(load("Q22_ACCOUNTING_PARITY.json")["status"] == "PASS", "parity")
    verify()


def main():
    prepare()
    pairs = {}
    variants = {}
    stress = {}
    audit = {}
    failed = {}

    def attempt(name, fn):
        try:
            fn()
        except Exception as e:
            import traceback

            failed[name] = (
                type(e).__name__ + ": " + str(e).replace(str(W), "<root>")[:185]
            )
            put(private / (name + ".err"), traceback.format_exc())
            print(name, failed[name], flush=True)

    def linear():
        data, w, o, fc, s, t, ts = dataset()
        from independent_v11 import interval_replay
        from c12_portfolio import stats as origstats

        with np.load(W / ".qfos_v020_work/daily_10bp_lag0.npz") as z:
            for k in ["EQ1", "EQ2"]:
                b = interval_replay(o, fc, w[k], t, 10, 0, s)
                check(
                    abs(b[:, :9] - z["raw"][list(z["names"]).index(k)]).max() < 1e-7,
                    "lag0",
                )
                audit[k + "_lag0_reference"] = origstats(b[:, :9])
        o1 = o[t:]
        fc1 = fc[t:]
        S = s[t - 1 : -2]
        eq = w["EQ1"][t - 1 : -2]
        close = np.array([v["perp"] for v in data.values()]).transpose(1, 0, 2)[:, :, 4]
        L = np.vstack([np.zeros(8), np.diff(np.log(close), axis=0)])
        short = np.array(
            [np.cov(L[i - 20 : i], rowvar=False) for i in range(t - 1, len(o) - 2)]
        )
        ratio = np.minimum(1, 0.06 / np.maximum(1e-30, risk(eq, short)))
        alt = eq * ratio[:, None]
        paths = {}
        scenarios = []
        for cap in [10000, 1000]:
            for bp in [10, 20, 40]:
                for op in [0, 5, 10]:
                    for name, z in [
                        ("U00", eq),
                        ("U01", w["EQ2"][t - 1 : -2]),
                        ("U08V", alt),
                    ]:
                        a = run(z, o1, fc1, S, ts, bp, cap, op)
                        row = perp(a, cap, ts, o1)
                        scenarios.append(dict(id=name, rt_bp=bp, monthly=op, **row[0]))
                        if (cap, bp, op) == (10000, 10, 0):
                            paths[name] = row
                            if name == "U08V":
                                WW = w["EQ1"].copy()
                                WW[t - 1 : -2] = z
                                independent = interval_replay(o, fc, WW, t, 10, 1, s)
                                err = abs(a[:, :17] - independent).max()
                                check(err < 1e-7, "independent U08V")
                                ex = risk(z, s[t:-1])
                                audit[name] = dict(
                                    max_error=err,
                                    scaled=int(sum(ratio < 1)),
                                    risk_over=int(sum(ex > 0.0600000001)),
                                    peak=ex.max(),
                                    same_risk_and_gross_control="pointwise collinear, matching yields identical targets",
                                    strategy_netting="one net vector only, no new sleeves",
                                    first_20day_ending_index=t - 2,
                                )
                                np.savez_compressed(
                                    private / "U08V.npz",
                                    target=z,
                                    ts=ts,
                                    ledger=a,
                                    pre_entry_multiplier=ratio,
                                )
        variants.update(paths)
        pairs["U08V"] = (paths["U08V"], paths["U00"])
        stress["linear"] = scenarios
        for k in ["U00", "U01", "U08V"]:
            a = paths[k][1]
            x = paths["U00"][1]
            check(len(a) == len(x), "dates")

    attempt("linear", linear)

    def six(uid):
        a = load(private / (uid + "_books.json"))
        r = {}
        err = {}
        for k, b in a.items():
            r[k], err[k] = native_view(b)
        chosen, ctrl = (
            ("PRIMARY", "GROSS_CONTROL")
            if uid == "U03B"
            else ("W1.PRIMARY", "C_GROSS.PRIMARY")
        )
        x = a[chosen]
        tr = x["trades"]
        asset = {}
        for sym in x["daily"][0]["holdings"]:
            final = x["daily"][-1]
            asset[sym] = float(final["holdings"][sym]) * final["close"][sym] - sum(
                int(f["side"]) * float(f["quantity"]) * float(f["fill_proxy"])
                + float(f["fee"])
                for f in tr
                if f["symbol"] == sym
            )
        check(
            abs(sum(asset.values()) - 180 - r[chosen][0]["net_profit"]) < 1e-7,
            "asset audit",
        )
        audit[uid] = dict(
            max_errors=err,
            contribution_before_opex=asset,
            largest_fill_realized=max(float(f["realized_pnl"]) for f in tr),
            rejections=len(x["rejections"]),
            original=load(private / (uid + "_audit.json")),
        )
        pairs[uid] = (r[chosen], r[ctrl])
        stress[uid] = {k: v[0] for k, v in r.items()}
        for name in [
            chosen,
            ctrl,
            ("RISK_CONTROL" if uid == "U03B" else "C_RISK.PRIMARY"),
        ]:
            variants[uid + "." + name] = r[name]

    def accel():
        with np.load(private / "U03A.npz") as a:
            btc = a["BTCUSDT_open"]
            btcr = np.r_[np.diff(btc) / btc[:-1], 0]
            for sym in ["BTCUSDT", "ETHUSDT"]:
                t = dates(a[sym + "_dates"])
                uid = "U03A." + sym[:3]
                sc = []
                primary = []
                for fee in [10, 20]:
                    for cap in [1000, 10000]:
                        for op in [0, 5, 10]:
                            for name in ["candidate", "past_match"]:
                                b = a[f"{sym}_{fee}_{name}_{cap}_{op}"]
                                g = b[:, 6]
                                m = sample(
                                    b[:, 0],
                                    cap,
                                    t,
                                    btcr,
                                    g,
                                    g,
                                    b[:, 3].sum(),
                                    b[:, 4].sum(),
                                    0,
                                    b[:, 7].sum(),
                                    (b[:, 5] / np.r_[cap, b[:-1, 0]]).sum(),
                                )
                                sc.append(
                                    dict(
                                        model=name,
                                        fee_side=fee,
                                        slip_side=fee / 2,
                                        monthly=op,
                                        **m[0],
                                    )
                                )
                                if (fee, cap, op) == (10, 1000, 5):
                                    primary.append(m)
                                    variants[uid + "." + name] = m
                pairs[uid] = tuple(primary)
                stress[uid] = sc
        audit["U03A"] = load(private / "U03A_audit.json")

    for name in ("U05", "U03B"):
        attempt(name, lambda: six(name))
    attempt("U03A", accel)
    check(pairs, "no eligible paths")
    study = {k: stats(*v) for k, v in pairs.items()}
    for rank, k in enumerate(sorted(study, key=lambda k: study[k]["block"]["14"]["p"])):
        x = study[k]
        h = (5 - rank) * x["block"]["14"]["p"]
        adj = min(1, max(h, adj if rank else 0))
        x["holm"] = adj
        x["statistical_gate"] = bool(
            adj < 0.05
            and min(z["lo_pp"] for z in x["block"].values()) > 0
            and x["leave_best_annual_pp"] > 0
        )
        print(k, x["delta_CAGR_pp"], x["annual_paired_pp"], adj, flush=True)
    table(
        "Q22_PORTFOLIO_COMPARISONS.csv",
        [dict(path=k, **v[0]) for k, v in variants.items()],
    )
    table(
        private / "paired_returns.csv",
        [
            dict(arm=k, date=d, net=a, control=b, delta=a - b)
            for k, (x, y) in pairs.items()
            for d, a, b in zip(x[2], x[1], y[1], strict=True)
        ],
    )
    save(
        "Q22_STATISTICAL_REVIEW.json",
        dict(study=study, DSR=None, PBO=None, independent_bets=None, failed=failed),
    )
    save("Q22_RISK_AND_COST_STRESS.json", stress)
    save("INDEPENDENT_AUDIT.json", audit)


if __name__ == "__main__":
    main()
