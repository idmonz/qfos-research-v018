"""Q23 historical comparisons on Q22's C8 book. No strategy selection."""

from pathlib import Path
import sys, json, itertools, hashlib, csv

D = Path(__file__).resolve().parent
Q = D.parent / "v0.22"
I = D / "internal"
I.mkdir(exist_ok=True)
sys.path.insert(0, str(Q))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return json.loads(Path(p).read_bytes())


reg = read(D / "Q23_PREREGISTRATION.json")
if (
    sha(D / "Q23_PREREGISTRATION.json")
    != "344cbe74d7fc063a3c3998a8c8d3eaab49cb1e336a9cda4664ab32a7023d714c"
):
    raise ValueError("registration")
for path, h in reg["Q22"].items():
    if sha(Q / path) != h:
        raise ValueError(path)
from boot import check, checkdisk, dataset, canon, table, np
from evaluate import perp, boot
from account import risk, run, publish
from scipy.stats import norm


def output(name, x):
    publish(D / name, canon(x) + b"\n")


def capture():
    # Observe the original seven pre-cap terms without replacing any calculation.
    raw = {"EQ1": [], "EQ2": []}

    def profile(frame, event, value):
        if (
            event != "call"
            or frame.f_code.co_name != "add"
            or not frame.f_code.co_filename.endswith("c7_replay_v11.py")
        ):
            return
        k = frame.f_locals["k"]
        if k not in raw:
            return
        a = frame.f_back.f_locals
        raw[k].append(
            (
                frame.f_locals["t"],
                np.stack(
                    [
                        a["trn"],
                        *[a["a"][c + k[-1]] for c in "xfr"],
                        a["sh"],
                        a["mr"],
                        a["br"],
                    ]
                ).copy()
                / 7,
            )
        )

    sys.setprofile(profile)
    try:
        ctx = dataset()
    finally:
        sys.setprofile(None)
    return ctx, raw


def scales(w, s):
    return np.minimum(
        1,
        np.minimum(
            1 / np.maximum(1e-30, abs(w).sum(1)), 0.06 / np.maximum(1e-30, risk(w, s))
        ),
    )


def strategies(c, idx, s, stamps):
    # idx denotes signal day, not fill day
    ret = np.vstack([np.zeros(8), np.diff(np.log(c), axis=0)])
    a = []
    l = []
    x = None
    for j in idx:
        if (int(stamps[j]) // 86400000 + 3) % 7 == 0 or x is None:
            y = ret[j - 90 : j]
            market = y.mean(1)

            def slope(mask):
                t = market[mask]
                check(t @ t > 0, "semivariance")
                return t @ y[mask] / (t @ t)

            x = slope(market < 0) - slope(market > 0)
            lottery = -np.maximum(0, ret[j - 30 : j].max(0))
            hist = y[-60:]
            m = hist.mean(1)
            m = m - m.mean()
            beta = m @ hist / (m @ m)
            beta -= beta.mean()

            def select(score):
                order = np.argsort(-score, kind="stable")
                z = np.zeros(8)
                z[order[:2]] = 0.25
                z[order[-2:]] = -0.25
                check(beta @ beta > 1e-16, "projection")
                z -= beta * (beta @ z) / (beta @ beta)
                check(abs(z).sum() > 1e-10, "rank")
                return z / abs(z).sum()

            wa, wl = select(x), select(lottery)
        a.append(wa)
        l.append(wl)
    return np.array(a), np.array(l)


def design(ctx, raw):
    data, w, o, fc, s, t, ts = ctx
    k = np.array([v["perp"] for v in data.values()], float).transpose(1, 0, 2)
    stamps = k[:, 0, 0].astype("int64")
    check(
        np.all(k[:, :, 0] == stamps[:, None]) and np.all(np.diff(stamps) == 86400000),
        "calendar",
    )
    idx = np.arange(t - 16, len(o) - 2)
    S = s[idx]
    ar, lr = strategies(k[:, :, 4], idx, S, stamps)
    books = {}
    groups = {}
    for key, y in [("A", ar), ("L", lr)]:
        books[key] = y * scales(y, S)[:, None]
    for key, entries in raw.items():
        z = np.stack([dict(entries)[j] for j in idx])
        total = z.sum(1)
        gross = scales(total, S)
        parts = z * gross[:, None, None]
        eq = w[key][idx]
        check(np.max(abs(eq - parts.sum(1))) < 1e-12, "C7 decomposition")
        books[key] = eq
        groups[key] = parts
        for u in ("A", "L"):
            n = key + "_ADD_" + u
            books[n] = (eq * 7 + books[u]) / 8
            groups[n] = np.stack([eq * 7 / 8, books[u] / 8], axis=1)
        z[:, 3] = lr / 7
        rr = z.sum(1)
        books[key + "_REPLACE_L"] = rr * scales(rr, S)[:, None]
        hedge = eq.copy()
        hedge[:, 0] -= 0.5 * (eq * S[:, :, 0]).sum(1) / S[:, 0, 0]
        books[key + "_HEDGE"] = hedge * scales(hedge, S)[:, None]
    check(len(idx) == 1080, "days")
    return books, groups, S


def metrics(a, cap, ts, o):
    m = perp(a, cap, ts, o)[0]
    m.update(
        price=a[:, 2].sum(),
        min_free_1x=a[:, 22].min(),
        reserve_utilization_max=max(a[:, 6]),
        nominal_fees_and_slip=a[:, 4:6].sum() + a[:, 18].sum(),
    )
    return m


def attribution(parts, a, o, fc, assets):
    # Allocate one actual net fee to sleeves in proportion to absolute desired trade.
    px = o[:-1]
    qty = parts * a[:, 19, None, None] / px[:, None, :]
    check(abs(qty.sum(1) - a[:, 9:17]).max() < 1e-8, "sleeves")
    delta = np.diff(qty, axis=0, prepend=np.zeros_like(qty[:1])) * px[:, None, :]
    terminal = qty[-1] * o[-1]

    def allocate(d):
        total = abs(d.sum(1, keepdims=True))
        return abs(d) * total / np.maximum(1e-30, abs(d).sum(1, keepdims=True)) * 0.0005

    costs = allocate(delta)
    costs[-1] += allocate(terminal[None])[0]
    pnl = qty * (np.diff(o, axis=0) - fc)[:, None, :] - costs
    check(
        abs(pnl.sum((1, 2)) - np.diff(np.r_[10000, a[:, 0]])).max() < 1e-7, "allocation"
    )
    r = pnl / np.r_[10000, a[:-1, 0]][:, None, None]

    def split(names, axis):
        returns = r.sum(axis)
        return {
            n: dict(
                pnl=pnl.sum(axis)[:, j].sum(),
                risk_share=np.cov(returns[:, j], a[:, 1])[0, 1]
                / np.var(a[:, 1], ddof=1),
                fee=costs.sum(axis)[:, j].sum(),
            )
            for j, n in enumerate(names)
        }

    return dict(
        virtual_unnetted_fee=(abs(delta).sum() + abs(terminal).sum()) * 0.0005,
        actual_fee=costs.sum(),
        by_asset=split(assets, 1),
        by_component=split(
            [
                "trend",
                "momentum",
                "funding",
                "reversal",
                "shock",
                "mean_reversion",
                "breakout",
            ]
            if parts.shape[1] == 7
            else ["original", "additional"],
            2,
        ),
    )


def main():
    checkdisk()
    ctx, raw = capture()
    data, w, o, fc, s, t, ts = ctx
    books, groups, S = design(ctx, raw)
    o = o[t:]
    fc = fc[t:]
    led = {}
    primary = []
    stress = []
    attrib = {}
    net = {}
    cache = {}
    for name, full in books.items():
        checkdisk()
        z = full[15:]
        check(risk(z, S[15:]).max() <= 0.060000001, "risk")
        for cap, op, bp, delay, sl in [
            *[
                (c, m, b, 0, 0)
                for c, m, b in itertools.product(
                    [10000, 1000], [0, 5, 10], [10, 0, 20, 40]
                )
            ],
            (10000, 0, 10, 1, 0),
            (10000, 0, 10, 0, 3),
        ]:
            a = run(
                full[14:-1] if delay else z,
                o,
                fc,
                S[14:-1] if delay else S[15:],
                ts,
                bp=bp,
                capital=cap,
                monthly=op,
                slip=sl,
            )
            m = metrics(a, cap, ts, o)
            stress.append(
                dict(
                    model=name,
                    monthly=op,
                    rt_bp=bp,
                    extra_day=delay,
                    half_spread_bp=sl / 3,
                    adverse_bp=2 * sl / 3,
                    **m,
                )
            )
            if cap == 10000 and op == 0:
                net[name, bp, delay, sl] = a[:, 1]
                if (bp, delay, sl) == (10, 0, 0):
                    if name in ["EQ1", "EQ2"]:
                        with np.load(Q / "internal" / (name + ".npz")) as ref:
                            check(np.array_equal(a, ref["ledger"]), "Q22 daily")
                    led[name] = a
                    cache[name + "_ledger"] = a
                    cache[name + "_target"] = z
                    if name in groups:
                        attrib[name] = attribution(
                            groups[name][15:], a, o, fc, list(data)
                        )
                    primary.append(
                        dict(
                            model=name,
                            entry_risk_over=int(sum(risk(z, s[t:-1]) > 0.0600000001)),
                            **m,
                        )
                    )
        print(name, flush=True)
    controls = []
    studies = {}

    def delta(x, y):
        return (x - y).mean() * 36500

    for name in reg["family"]:
        base = name[:3] if "_" in name else None
        a = led[name]
        r = a[:, 1]
        b = led[base][:, 1] if base else r * 0
        d = r - b
        dates = ts[:-1].astype("datetime64[ms]").astype("datetime64[M]")
        months = {str(m): float(d[dates == m].sum()) for m in np.unique(dates)}
        best = max(months, key=months.get)
        scenarios = {}
        for bp, delay, sl in [
            (0, 0, 0),
            (20, 0, 0),
            (40, 0, 0),
            (10, 1, 0),
            (10, 0, 3),
        ]:
            scenarios[f"{bp}_{delay}_{sl}"] = delta(
                net[name, bp, delay, sl], net[base, bp, delay, sl] if base else 0
            )
        if base:
            for what in ["gross", "risk"]:
                x, y = [books[n][15:] for n in [name, base]]
                levels = [
                    abs(v).sum(1) if what == "gross" else risk(v, S[15:])
                    for v in (x, y)
                ]
                floor = np.minimum(*levels)
                control = [
                    run(
                        z * (floor / np.maximum(level, 1e-30))[:, None],
                        o,
                        fc,
                        S[15:],
                        ts,
                    )
                    for z, level in zip((x, y), levels)
                ]
                controls.append(
                    dict(
                        arm=name,
                        baseline=base,
                        match=what,
                        delta_pp=delta(control[0][:, 1], control[1][:, 1]),
                        candidate_final=control[0][-1, 0],
                        control_final=control[1][-1, 0],
                    )
                )
        blocks = {}
        for length in [7, 14, 28]:
            out = boot(d, length)
            se = out["se_pp"]
            z = norm.ppf(1 - 0.05 / 16)
            del out["power_0_5pp"]
            out.update(
                MDE80_pp=(z + norm.ppf(0.80)) * se,
                power_1pp=norm.sf(z - 1 / se) + norm.cdf(-z - 1 / se),
            )
            blocks[str(length)] = out
        studies[name] = dict(
            base=base or "CASH",
            annual_pp=delta(r, b),
            corr=float(np.corrcoef(r, b)[0, 1]) if base else None,
            block=blocks,
            best_month=best,
            without_best_pp=d[dates != np.datetime64(best)].mean() * 36500,
            scenarios_pp=scenarios,
            months=months,
        )
    adj = 0
    for i, k in enumerate(
        sorted(studies, key=lambda k: studies[k]["block"]["14"]["p"])
    ):
        v = studies[k]
        adj = max(adj, min(1, (8 - i) * v["block"]["14"]["p"]))
        v["holm"] = adj
        v["screen"] = bool(
            adj < 0.05
            and v["annual_pp"] >= 1
            and min(b["lo_pp"] for b in v["block"].values()) > 0
            and min(
                v["without_best_pp"],
                v["scenarios_pp"]["40_0_0"],
                v["scenarios_pp"]["10_1_0"],
            )
            > 0
        )
    table(D / "Q23_PORTFOLIO_COMPARISONS.csv", primary)
    table(D / "Q23_COST_AND_CAPITAL_EFFICIENCY.csv", stress)
    table(D / "Q23_MATCHED_CONTROLS.csv", controls)
    np.savez_compressed(I / "books.npz", **cache, ts=ts)
    table(
        I / "pairs.csv",
        [
            dict(arm=n, utc=int(date), candidate=r, base=b, delta=r - b)
            for n, x in studies.items()
            for date, r, b in zip(
                ts[:-1],
                led[n][:, 1],
                led[x["base"]][:, 1] if x["base"] != "CASH" else np.zeros(1065),
                strict=True,
            )
        ],
    )
    output("Q23_STATS.json", studies)
    output("Q23_ATTRIBUTION.json", attrib)
    print("DONE", len(led), len(stress), len(controls), flush=True)


if __name__ == "__main__":
    main()
