"""Paired Sharpe, leave-out diagnostics, HAC and local family diagnostics only."""

from scipy.stats import norm

from matrix import D, ck, cscv, dsr, emit, hac, hac_factor, load, np, sr
from stack import keys


def bootstrap(x, b, B=19999):
    n = len(x)
    z = np.column_stack([x, x**2])
    cs = np.vstack([np.zeros(z.shape[1]), np.cumsum(np.vstack([z, z[:b]]), 0)])
    chunks = cs[b : b + n] - cs[:n]
    k, j = divmod(n, b)
    rng = np.random.default_rng(240610 + b)
    dist = []
    for pos in range(0, B, 180):
        ids = rng.integers(n, size=(min(180, B - pos), k + 1))
        sums = chunks[ids[:, :-1]].sum(1) + cs[ids[:, -1] + j] - cs[ids[:, -1]]
        mu, sq = np.split(sums / n, 2, axis=1)
        sigma = np.sqrt(np.maximum(0, (sq - mu**2) * n / (n - 1)))
        ck(sigma.min() > 1e-15, "degenerate bootstrap")
        stat = mu / sigma * np.sqrt(365)
        dist.append(
            np.stack(
                [stat[:, :-1] - stat[:, [-1]], (mu[:, :-1] - mu[:, [-1]]) * 36500],
                axis=2,
            )
        )
    return np.vstack(dist)


def episode(a, o, fc):
    # Allocate same-sign size changes to current episode. On flips split close vs open.
    q = a[:, 9:17]
    nav = np.r_[10000, a[:-1, 0]]
    episodes = []
    reconstructed = np.zeros(len(a))
    for i in range(8):
        y = q[:, i]
        jumps = np.flatnonzero(np.diff(np.sign(y))) + 1
        for block in np.split(np.arange(len(y)), jumps):
            j, k = block[0], block[-1] + 1
            if not y[j]:
                continue
            piece = np.zeros(len(y))
            piece[block] = (
                y[block] * (np.diff(o[:, i])[block] - fc[block, i])
                - 0.0005 * abs(np.diff(y[block], prepend=0) * o[block, i])
            ) / nav[block]
            end = min(k, len(y) - 1)
            piece[end] -= 0.0005 * abs(y[k - 1] * o[k, i]) / nav[end]
            reconstructed += piece
            episodes.append((float(piece.sum()), i, int(j), int(k), piece))
    ck(abs(a[:, 1] - reconstructed).max() < 1e-10, "episode")
    amt, i, j, k, v = max(episodes, key=lambda x: x[0])
    return a[:, 1] - v, {
        "asset": i,
        "begin": j,
        "end": k,
        "net_return_sum": amt,
        "count": len(episodes),
    }


def main():
    a = load("stack.npz")
    m = load("ALPHA_RETURN_MATRIX.npz")
    px = m["opens"][285:]
    fc = m["fund_unit"][285:]
    under = (np.diff(px, axis=0) - fc) / px[:-1]
    factors = np.c_[under[:, 0], under[:, 1:].mean(1) - under[:, 0]]
    book = a["base"]
    r = book[:, :, 1]
    labels = keys + ["NESTED"]
    b = r[:, -1]
    months = a["dates"][:-1].astype("datetime64[ms]").astype("datetime64[M]")
    data = list(
        __import__("csv").DictReader((D / "PORTFOLIO_STACKING_COMPARISONS.csv").open())
    )
    report = {}
    for i, name in enumerate(labels):
        y = r[:, i]
        d = y - b
        best = np.argmax(d)
        month = max(np.unique(months), key=lambda k: d[months == k].sum())
        reduced, trade = episode(book[:, i], px, fc)

        def drop(mask, y=y):
            return float(sr(y[mask]) - sr(b[mask]))

        stress = {
            k: sr(a[k][:, i, 1]) - sr(a[k][:, -1, 1])
            for k in ["fee40", "slip3", "delay"]
        }
        stress.update(
            no_day=drop(np.arange(len(b)) != best),
            no_month=drop(months != month),
            no_trade=sr(reduced) - sr(b),
        )
        report[name] = {
            "base": "EQ2",
            "delta_SR": sr(y) - sr(b),
            "delta_pp": d.mean() * 36500,
            "vs_EQ1": sr(y) - sr(r[:, -2]),
            "vs_stage_EW": (sr(y) - sr(r[:, 7 * (i // 7)])) if i < 35 else None,
            "MDD_increase_pp": float(data[i]["MDD_pct"]) - float(data[-1]["MDD_pct"]),
            "HAC_annual_pp_lo_hi_p": hac(d, 14),
            "HAC_factor_delta": hac_factor(d, factors, 14),
            "best_day": int(best),
            "best_month": str(month),
            "episode": trade,
            "stress_delta_SR": stress,
            "blocks": {},
        }
    for bl in (7, 14, 28):
        dist = bootstrap(np.c_[r[:, :36], b], bl)
        for i, x in enumerate(report.values()):
            u, v = dist[:, i].T
            p = (
                1 + np.count_nonzero(abs(u - x["delta_SR"]) >= abs(x["delta_SR"]))
            ) / 20000
            se = u.std(ddof=1)
            x["blocks"][str(bl)] = {
                "sr_ci": np.quantile(u, [0.025, 0.975]).tolist(),
                "pp_ci": np.quantile(v, [0.025, 0.975]).tolist(),
                "p": p,
                "se": se,
                "mde80": (norm.ppf(1 - 0.05 / 72) + norm.ppf(0.8)) * se,
            }
        print("bootstrap", bl, flush=True)
    adj = 0
    for j, x in enumerate(
        sorted(report.values(), key=lambda x: x["blocks"]["14"]["p"])
    ):
        adj = max(adj, min(1, (36 - j) * x["blocks"]["14"]["p"]))
        x["holm"] = adj
        ok = {
            "effect": x["delta_SR"] >= 0.10,
            "holm": adj < 0.05,
            "positive": all(z["sr_ci"][0] > 0 for z in x["blocks"].values()),
            "net_noninferior": all(z["pp_ci"][0] > -1 for z in x["blocks"].values()),
            "MDD": x["MDD_increase_pp"] <= 1,
            "stress": min(x["stress_delta_SR"].values()) > 0,
        }
        x["failed_gates"] = [k for k, v in ok.items() if not v]
        x["pass"] = all(ok.values())
    emit("PORTFOLIO_LEVEL_STATISTICAL_REVIEW.json", report)
    unique = []
    for i in range(36):
        if not any(np.max(abs(r[:, i] - r[:, j])) < 1e-12 for j in unique):
            unique.append(i)
    local = r[:, unique]
    c = cscv(local, 10)
    c.pop("logits")
    emit(
        "SELECTION_DIAGNOSTICS.json",
        {
            "global_dsr": None,
            "global_pbo": None,
            "global_haircut": None,
            "reason": "Global selection count, dependence and trial lineage unresolved. CSCV ranks already produced walk-forward outputs only. No independent confirmation.",
            "columns": [labels[i] for i in unique],
            "local_CSCV": c,
            "DSR_scenarios_only": dsr(local, (len(unique), 36, 100, 1000)),
        },
    )
    print("PASS", len(unique), sum(x["pass"] for x in report.values()))


if __name__ == "__main__":
    main()
