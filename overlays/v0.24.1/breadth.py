"""Observed dependence, exact tie-aware finite tail rates and grouped contribution risk."""

from itertools import combinations

from matrix import (
    D,
    V,
    ck,
    emit,
    families,
    hac_factor,
    load,
    names,
    np,
    read,
    reg,
    save,
    table,
)
from stack import keys


def rank(x):
    vals = np.maximum(np.linalg.eigvalsh(x), 0)
    vals = vals[vals > 1e-15 * vals.max()]
    z = vals / vals.sum()
    return float(np.exp(-z @ np.log(z)))


def breadth(r, labels):
    keep = r.std(0) > 1e-14
    r = r[:, keep]
    ids = np.array(labels)[keep]
    cov = np.atleast_2d(np.cov(r.T))
    total = r.sum(1)
    p = cov.sum(1) / cov.sum()
    a = abs(p) / sum(abs(p))
    return {
        "active": int(keep.sum()),
        "cov_rank": rank(cov),
        "corr_rank": rank(np.atleast_2d(np.corrcoef(r.T))),
        "DR": r.std(0, ddof=1).sum() / total.std(ddof=1),
        "effective_abs_risk": 1 / (a @ a),
        "risk_shares": dict(zip(ids.tolist(), p.tolist())),
    }


def pair(x, y):
    if len(x) < 3 or min(x.std(), y.std()) < 1e-14:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def dd(r):
    nav = np.vstack([np.ones(r.shape[1]), np.cumprod(1 + r, axis=0)])
    return nav[1:] < np.maximum.accumulate(nav)[1:] - 1e-13


def main():
    m = load("ALPHA_RETURN_MATRIX.npz")
    a = load("stack.npz")
    r = m["net"]
    ck(m["observed"].all() and np.isfinite(r).all(), "gaps")
    t = m["target"]
    o = m["opens"]
    u = (np.diff(o, axis=0) - m["fund_unit"]) / o[:-1]
    fac = np.c_[u[:, 0], u[:, 1:].mean(1) - u[:, 0]]
    mask = u.mean(1) < 0
    X = np.c_[np.ones(len(r)), fac]
    resid = r - X @ np.linalg.lstsq(X, r, rcond=None)[0]
    under = dd(r)
    stress = r <= np.quantile(r, 0.05, axis=0)
    stress &= r < 0
    w = np.lib.stride_tricks.sliding_window_view(r, 90, axis=0)
    w = w - w.mean(2, keepdims=True)
    z = np.sqrt((w * w).sum(2))
    roll = np.einsum("ijk,ilk->ijl", w, w)
    denom = z[:, :, None] * z[:, None, :]
    roll = np.divide(roll, denom, out=np.full_like(roll, np.nan), where=denom > 1e-20)
    save("ROLLING_CORRELATIONS.npz", corr=roll, open_day=m["ts"][89:-1])
    pairs = []
    overlap = []
    for i, j in combinations(range(12), 2):
        x = roll[:, i, j]
        x = x[np.isfinite(x)]
        both = int((stress[:, i] & stress[:, j]).sum())
        l, h = t[:, i], t[:, j]
        common = np.minimum(abs(l), abs(h))
        smaller = np.minimum(abs(l).sum(1), abs(h).sum(1)).sum()
        pairs.append(
            {
                "left": names[i],
                "right": names[j],
                "pnl": pair(r[:, i], r[:, j]),
                "downside": pair(r[mask, i], r[mask, j]),
                "down_days": int(mask.sum()),
                "residual": pair(resid[:, i], resid[:, j]),
                "drawdown_jaccard": (under[:, i] & under[:, j]).sum()
                / (under[:, i] | under[:, j]).sum(),
                "tail_both": both,
                "left_losses": int(stress[:, i].sum()),
                "right_losses": int(stress[:, j].sum()),
                "right_given_left": both / stress[:, i].sum(),
                "left_given_right": both / stress[:, j].sum(),
                "rolling_valid": len(x),
                "rolling_undefined": len(roll) - len(x),
                "roll_p05": np.quantile(x, 0.05),
                "roll_median": np.median(x),
                "roll_p95": np.quantile(x, 0.95),
            }
        )
        overlap.append(
            {
                "left": names[i],
                "right": names[j],
                "same_family": bool(families[i] == families[j]),
                "joint_held": int(((abs(l).sum(1) > 0) & (abs(h).sum(1) > 0)).sum()),
                "same_direction_share": common[l * h > 0].sum() / smaller,
                "opposing_share": common[l * h < 0].sum() / smaller,
            }
        )
    table("CORRELATION_AND_TAIL_DEPENDENCE.csv", pairs)
    groups = list(dict.fromkeys(reg["family"]))
    grouped = np.stack([r[:, families == k].mean(1) for k in groups], 1)
    past = read(V / "METHODOLOGY_MAP.json")
    emit(
        "ECONOMIC_MECHANISM_OVERLAP.json",
        {
            "sources": [
                {
                    k: x[k]
                    for k in [
                        "id",
                        "experiment_id",
                        "effect_size",
                        "negative_result",
                        "evidence",
                    ]
                }
                for x in past
                if x["id"]
                in [
                    "frequency",
                    "universe",
                    "netting",
                    "multiplicity",
                    "portfolio",
                    "ERC",
                ]
            ],
            "candidates": [
                {"model": k, "family": f, "payer_risk": s}
                for k, f, s in zip(names, reg["family"], reg["mechanisms"])
            ],
            "overlap": overlap,
        },
    )
    policies = {}
    for name in keys + ["NESTED"]:
        y = a[name + "_return_net"]
        z = np.stack([y[:, families == k].sum(1) for k in groups], 1)
        policies[name] = {
            "sleeves": breadth(y, names),
            "groups": breadth(z, groups),
            "fee": a[name + "_fee"].sum(),
            "no_net_fee_proxy": a[name + "_virtual"].sum(),
        }
    hist = read(D / "INTEGRATED_SLEEVE_CONTRIBUTIONS.json")
    hist_eff = {k: breadth(m[k + "_return_net"], v["labels"]) for k, v in hist.items()}
    more = {}
    for k in ["EQ1", "EQ2"]:
        x = np.c_[m[k][:, 1], m["L"][:, 1]]
        adj = x - X @ np.linalg.lstsq(X, x, rcond=None)[0]
        tail = x <= np.quantile(x, 0.05, axis=0)
        water = dd(x)
        more[k] = {
            "residual": pair(*adj.T),
            "down": pair(*x[mask].T),
            "joint_loss": int(tail.all(1).sum()),
            "L_tail_given_EQ": tail.all(1).sum() / tail[:, 0].sum(),
            "dd_jaccard": water.all(1).sum() / water.any(1).sum(),
            "rolling90_quantiles": np.quantile(
                [pair(*x[i : i + 90].T) for i in range(len(x) - 89)], [0.05, 0.5, 0.95]
            ).tolist(),
        }
    emit(
        "EFFECTIVE_ALPHA_BREADTH.json",
        {
            "standalone": breadth(r, names),
            "family_average": breadth(grouped, groups),
            "residual": breadth(resid, names),
            "history": hist_eff,
            "portfolio": policies,
            "L_with_EQ": more,
            "factor_HAC": {
                k: hac_factor(r[:, i], fac, 14) for i, k in enumerate(names)
            },
        },
    )
    print("PASS", len(pairs), len(groups))


if __name__ == "__main__":
    main()
