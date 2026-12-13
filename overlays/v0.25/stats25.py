"""Pre-registered paired, calendar-based descriptive bootstrap."""

from base25 import load, reg, np, emit, check
from scipy.stats import norm


def sr(x):
    s = x.std(axis=-1, ddof=1)
    return np.divide(
        x.mean(axis=-1) * np.sqrt(365), s, out=np.full_like(s, np.nan), where=s > 1e-14
    )


def es(x):
    n = int(np.ceil(x.shape[-1] * 0.05))
    return -np.partition(x, n - 1, axis=-1)[..., :n].mean(-1)


def metric(k, x, y, g, h):
    if k == "VOL":
        return 1 - es(x) / es(y)
    if k == "CASH":
        return 36500 * (x.mean(-1) / g.mean(-1) - y.mean(-1) / h.mean(-1))
    return (x - y).mean(-1) * 36500


def mdd(x):
    v = np.r_[10000, x[:, 0]]
    return np.max(1 - v / np.maximum.accumulate(v)) * 100


def boot(k, a, b, l):
    n = len(a)
    rng = np.random.default_rng(250000 + l)
    r, s = a[:, 1], b[:, 1]
    g, h = a[:, 5], b[:, 5]
    out = []
    for pos in range(0, 19999, 250):
        j = rng.integers(n, size=(min(250, 19999 - pos), (n + l - 1) // l))
        ids = (j[:, :, None] + np.arange(l)) % n
        ix = ids.reshape(len(j), -1)[:, :n]
        x, y = r[ix], s[ix]
        other = (x - y).mean(1) * 36500 if k in ["VOL", "CASH"] else sr(x) - sr(y)
        out.append(np.c_[metric(k, x, y, g[ix], h[ix]), other])
    x, z = np.vstack(out).T
    point = metric(k, r, s, g, h)
    check(np.isfinite(x).all(), "bootstrap")
    return dict(
        ci=np.quantile(x, [0.025, 0.975]),
        p=(1 + np.count_nonzero(abs(x - point) >= abs(point))) / 20000,
        mde80=(norm.ppf(1 - 0.05 / 20) + norm.ppf(0.8)) * x.std(ddof=1),
        noninferiority_ci=np.quantile(z, [0.025, 0.975])
        if np.isfinite(z).all()
        else None,
    )


def main():
    a = load("books.npz")
    m = load("m3books.npz")
    r = {}
    for k, (role, _) in reg["trials"].items():
        if k == "OPTIONS":
            r[k] = dict(
                role=role,
                p=1,
                point=None,
                failed_gates=["chain_and_hedge_unavailable"],
                status="BLOCKED",
                **{"pass": False},
            )
            continue
        if k in ("MM", "M3FLOW"):
            pool, left, right = m, "ZERO_" + k, "ZERO_REF"
        elif k == "VOL":
            pool, left, right = a, "EQ2_VOL", "EQ2"
        elif k == "CASH":
            pool, left, right = a, "EQ2_CASH", "EQ2_RESERVE"
        else:
            pool, left, right = a, k, ("PASSIVE" if k == "GRID" else "ZERO")
        x, y = pool[left], pool[right]
        point, stress = [
            metric(k, u[:, 1], v[:, 1], u[:, 5], v[:, 5])
            for u, v in zip(x, y, strict=True)
        ]
        blocks = {str(l): boot(k, x[0], y[0], l) for l in [7, 14, 28]}
        r[k] = dict(
            role=role,
            book=left,
            control=right,
            point=point,
            double=stress,
            p=blocks["14"]["p"],
            blocks=blocks,
            minimum=0.1 if k == "VOL" else 1.0,
            mdd_worse_pp=mdd(x[0]) - mdd(y[0]),
            gross_max_abs=np.max(abs(x[0, :, 5] - y[0, :, 5])) if k == "CASH" else None,
            days=len(x[0]),
        )
    adj = 0
    for i, (k, d) in enumerate(sorted(r.items(), key=lambda item: item[1]["p"])):
        adj = max(adj, min(1, (10 - i) * d["p"]))
        d["holm"] = adj
        if k == "OPTIONS":
            continue
        ni = [v["noninferiority_ci"] for v in d["blocks"].values()]
        gates = dict(
            minimum=d["point"] >= d["minimum"],
            holm=adj < 0.05,
            interval=min(v["ci"][0] for v in d["blocks"].values()) > 0,
            noninferiority=all(
                z is not None and z[0] > (-1 if k in ("VOL", "CASH") else -0.1)
                for z in ni
            ),
            mdd=d["mdd_worse_pp"] <= (0 if k == "VOL" else 1),
            stress=d["double"] > 0,
            coverage=k not in ["MM", "M3FLOW"],
            matched=k != "CASH" or d["gross_max_abs"] <= 1e-10,
        )
        d["failed_gates"] = [n for n, v in gates.items() if not v]
        d["pass"] = all(gates.values())
        d["status"] = (
            "UNRESOLVED"
            if any(z is None for z in ni)
            or d["blocks"]["14"]["mde80"] > d["minimum"]
            or k in ("MM", "M3FLOW")
            else "HISTORICAL_ONLY"
            if d["pass"]
            else "NOT_ACCEPTED"
        )
        print(k, round(float(d["point"]), 4), adj, d["status"], d["failed_gates"])
    emit("Q25_STATISTICS.json", r)


if __name__ == "__main__":
    main()
