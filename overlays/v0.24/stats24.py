"""Bootstrapped paired endpoints using shared circular block indices for both books."""

from scipy.stats import norm

from portfolio24 import I, baseof, np, output, reg, require, table


def sufficient(x, a):
    r = a[:, 1]
    return np.column_stack([r, a[:, 8], x, x * r[:, None]])


def H(m):
    c = abs(m[..., 10:18] - m[..., 2:10] * m[..., 0, None])
    w = c / np.maximum(c.sum(-1, keepdims=True), 1e-30)
    return (w * w).sum(-1)


def endpoints(m, kind):
    a = m[..., :18]
    b = m[..., 18:]
    d = (a[..., 0] - b[..., 0]) * 36500
    if kind == "income":
        return d, d
    if kind == "concentration":
        return H(b) - H(a), d
    return 1 - a[..., 1] / b[..., 1], d


def sample(x, block, kind):
    n = len(x)
    k, rem = divmod(n, block)
    rng = np.random.default_rng(24001213 + block)
    cs = np.vstack([np.zeros(x.shape[1]), np.cumsum(np.vstack([x, x[:block]]), axis=0)])
    chunk = cs[block : block + n] - cs[:n]
    met = []
    returns = []
    for pos in range(0, 19999, 300):
        ix = rng.integers(n, size=(min(300, 19999 - pos), k + 1))
        y = (chunk[ix[:, :k]].sum(axis=1) + cs[ix[:, -1] + rem] - cs[ix[:, -1]]) / n
        a, b = endpoints(y, kind)
        met.extend(a)
        returns.extend(b)
    return np.array(met), np.array(returns)


def summarize(dist, point, target):
    lo, hi = np.quantile(dist, [0.025, 0.975])
    se = np.std(dist, ddof=1)
    z = norm.ppf(1 - 0.05 / 18)
    return {
        "lo": lo,
        "hi": hi,
        "se": se,
        "mde80": (z + norm.ppf(0.8)) * se,
        "p": (1 + int(sum(abs(dist - point) >= abs(point)))) / 20000,
        "power": float(norm.sf(z - target / se) + norm.cdf(-z - target / se))
        if se > 0
        else None,
    }


def evaluate(cache, stress, primary, ts):
    a = {r["model"]: r for r in primary}
    report = {}
    pairs = []
    months = ts[:-1].astype("datetime64[ms]").astype("datetime64[M]")
    for kind, names in reg["families"].items():
        target = {"income": 1, "concentration": 0.02, "execution": 0.1}[kind]
        for name in names:
            b = baseof(name)
            m = sufficient(cache[name + "_asset"], cache[name + "_ledger"])
            ctl = (
                sufficient(cache[b + "_asset"], cache[b + "_ledger"])
                if b != "CASH"
                else m * 0
            )
            x = np.column_stack((m, ctl))
            point, annual = endpoints(x.mean(0), kind)
            delta = m[:, 0] - ctl[:, 0]
            pairs.extend(
                {
                    "model": name,
                    "date": int(date),
                    "candidate": r,
                    "control": s,
                    "delta": r - s,
                }
                for date, r, s in zip(ts[:-1], m[:, 0], ctl[:, 0], strict=True)
            )
            best = max(np.unique(months), key=lambda v: delta[months == v].sum())
            leave = delta[months != best].mean() * 36500
            blocks = {}
            for block in [7, 14, 28]:
                results, net = sample(x, block, kind)
                blocks[str(block)] = {
                    "endpoint": summarize(results, point, target),
                    "annual_pp": summarize(net, annual, 1),
                }
            adverse = {}
            for bp, day, slip in [(40, 0, 0), (10, 1, 0), (10, 0, 3)]:
                left = stress[name, bp, day, slip]
                right = stress[b, bp, day, slip] if b != "CASH" else {"mean_pp": 0}
                effect = left["mean_pp"] - right["mean_pp"]
                metric = (
                    effect
                    if kind == "income"
                    else right["hhi"] - left["hhi"]
                    if kind == "concentration"
                    else 1 - left["turn"] / right["turn"]
                )
                adverse[f"{bp}_{day}_{slip}"] = {
                    "endpoint": metric,
                    "annual_pp": effect,
                }
            report[name] = {
                "base": b,
                "kind": kind,
                "point": point,
                "minimum": target,
                "annual_pp": annual,
                "best_month": str(best),
                "without_best_pp": leave,
                "blocks": blocks,
                "stress": adverse,
                "mdd_increase_pp": a[name]["MDD_pct"]
                - a.get(b, {"MDD_pct": 0})["MDD_pct"],
            }
    adj = 0
    for rank, name in enumerate(
        sorted(report, key=lambda n: report[n]["blocks"]["14"]["endpoint"]["p"])
    ):
        v = report[name]
        base = v["blocks"]["14"]["endpoint"]
        adj = max(adj, min(1, (9 - rank) * base["p"]))
        v["holm"] = adj
        income = v["kind"] == "income"
        gates = {
            "effect": v["point"] >= v["minimum"],
            "holm": adj < 0.05,
            "interval": min(z["endpoint"]["lo"] for z in v["blocks"].values()) > 0,
            "retention": (
                v["without_best_pp"] > 0
                if income
                else min(z["annual_pp"]["lo"] for z in v["blocks"].values()) > -1
                and v["mdd_increase_pp"] <= 1
            ),
            "robust": all(
                v["stress"][k]["endpoint"] > 0
                and v["stress"][k]["annual_pp"] > (0 if income else -1)
                for k in ["40_0_0", "10_1_0"]
            ),
        }
        v["failed_gates"] = [k for k, passed in gates.items() if not passed]
        v["pass"] = all(gates.values())
        print(
            name,
            round(v["point"], 5),
            round(v["annual_pp"], 4),
            adj,
            v["pass"],
            flush=True,
        )
    require(len(report) == 9, "family")
    table(I / "paired.csv", pairs)
    output("Q24_STATISTICAL_REVIEW.json", report)
