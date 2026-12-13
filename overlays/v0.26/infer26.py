"""Preregistered comparisons. Negative estimates can also have small two-sided p."""

from common26 import load, np, read, D, emit, check
from scipy.stats import norm
from stats25 import sr, mdd


def infer(a, b, scale, length):
    n = len(a)
    rng = np.random.default_rng(260000 + length)
    x, y = a[:, 1], b[:, 1]
    point = scale * (x - y).mean()
    draws = []
    for i in range(0, 19999, 250):
        ids = rng.integers(n, size=(min(19999 - i, 250), (n + length - 1) // length))
        ix = ((ids[:, :, None] + np.arange(length)) % n).reshape(len(ids), -1)[:, :n]
        left, right = x[ix], y[ix]
        draws.append(np.c_[scale * (left - right).mean(1), sr(left) - sr(right)])
    v, s = np.vstack(draws).T
    return dict(
        annual_pp=point,
        ci=np.quantile(v, [0.025, 0.975]),
        sr_ci=np.quantile(s, [0.025, 0.975]) if np.isfinite(s).all() else None,
        p=(1 + sum(abs(v - point) >= abs(point))) / 20000,
        mde=(norm.ppf(0.995) + norm.ppf(0.8)) * v.std(ddof=1),
    )


def main():
    data = load("ledger.npz")
    stats = {}
    for k, ctrl in dict(
        GATE="ALWAYS", VENUE="GATE", MEMFLOW="MEMORY", INVERSE="ALWAYS"
    ).items():
        a, b = data[k], data[ctrl]
        capital = k == "INVERSE"

        def view(x):
            y = x.copy()
            if capital:
                y[:, 0] -= 5000
                check(min(y[:, 0]) > 0, "budget")
                y[:, 1] = y[:, 0] / np.r_[5000, y[:-1, 0]] - 1
                y[:, 5] *= np.r_[10000, x[:-1, 0]] / np.r_[5000, y[:-1, 0]]
                y[:, 0] *= 2
            return y

        x, y = view(a[0]), view(b[0])
        blocks = {str(l): infer(x, y, 36500, l) for l in [7, 14, 28]}
        stress = 36500 * (view(a[1])[:, 1] - view(b[1])[:, 1]).mean()
        annual = blocks["14"]["annual_pp"]
        m = max(z["mde"] for z in blocks.values())
        stats[k] = dict(
            control=ctrl,
            capital=5000 if capital else 10000,
            delta_net=a[0, -1, 0] - b[0, -1, 0],
            annual_pp=annual,
            stress=stress,
            mdd_delta=mdd(x) - mdd(y),
            p=blocks["14"]["p"],
            block=blocks,
            planning_mde=m,
            per_gross=36500
            * (x[:, 1].mean() / x[:, 5].mean() - y[:, 1].mean() / y[:, 5].mean()),
        )
    e = read(D / "EXECUTION.json")
    stats["ABSORB"] = dict(
        control="CASH",
        p=1,
        observed=e["totals"]["net_known"],
        failed_gates=["lost_exits", "execution", "power"],
        status="PARTIAL_UNIDENTIFIED",
    )
    adj = 0
    for i, k in enumerate(sorted(stats, key=lambda n: stats[n]["p"])):
        d = stats[k]
        adj = max(adj, min(1, (5 - i) * d["p"]))
        d.update(holm=adj, authority=0)
        if k != "ABSORB":
            blocks = d["block"].values()
            gates = dict(
                minimum=d["annual_pp"] >= 1,
                mdd=d["mdd_delta"] <= 1,
                holm=adj < 0.05,
                positive=all(x["ci"][0] > 0 for x in blocks),
                stress=d["stress"] > 0,
                power=d["planning_mde"] <= 1,
            )
            if k == "INVERSE":
                gates.update(
                    ex_ante_match=False,
                    per_gross=d["per_gross"] >= 1,
                    noninferior=all(x["ci"][0] > -1 for x in blocks),
                )
            else:
                gates["noninferior"] = all(
                    x["sr_ci"] is not None and x["sr_ci"][0] > -0.1 for x in blocks
                )
            d.update(
                status="HISTORICAL_GATES_UNMET"
                if not all(gates.values())
                else "HISTORICAL_ONLY",
                failed_gates=[n for n, v in gates.items() if not v],
            )
        d["pass"] = False
        print(k, d.get("annual_pp"), adj, d["failed_gates"])
    emit("STATS26.json", stats)


if __name__ == "__main__":
    main()
