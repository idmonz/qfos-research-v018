"""Refit rank order and all estimators inside each split. No post-ranking on the outer timeline."""

from itertools import combinations

from scipy.cluster.hierarchy import cut_tree, leaves_list, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

from matrix import (
    I,
    ck,
    e,
    emit,
    erc,
    families,
    lines,
    load,
    names,
    np,
    reg,
    run,
    save,
    sha,
    shrink_cov,
    sr,
    table,
)

stages = reg["stages"]
policies = reg["policies"]
keys = [f"{n}_{p}" for n in stages for p in policies]


def tree(x, method):
    d = np.sqrt(np.maximum(0, (1 - np.corrcoef(x.T)) * 0.5))
    return linkage(squareform(d, checks=False), method=method)


def equal(v):
    return np.array([1 / np.sum(v == i) / len(set(v)) for i in v])


def hrp(x, cov):
    order = leaves_list(tree(x, "single"))
    w = np.ones(len(order))

    def split(a):
        if len(a) < 2:
            return
        u, v = a[: len(a) // 2], a[len(a) // 2 :]

        def variance(j):
            b = cov[np.ix_(j, j)]
            y = 1 / np.diag(b)
            return y @ b @ y / y.sum() ** 2

        left, right = variance(u), variance(v)
        w[u] *= right / (left + right)
        w[v] *= left / (left + right)
        split(u)
        split(v)

    split(order)
    return w


def weights(r):
    ck(len(r) >= 120 and np.isfinite(r).all(), "training gaps")
    eligible = np.flatnonzero(r.std(0, ddof=1) > 1e-7)
    ck(len(eligible) == 12, "unavailable candidate")
    corr = np.corrcoef(r.T)
    order = [0]
    while len(order) < len(names):
        remaining = [i for i in eligible if i not in order]
        order.append(
            int(
                min(
                    remaining,
                    key=lambda j: (
                        families[j] in families[order],
                        abs(corr[j, order]).mean(),
                        j,
                    ),
                )
            )
        )
    out = []
    for n in stages:
        ids = order[:n]
        x = r[:, ids]
        if n == 1:
            ws = np.ones((7, 1))
        else:
            sd = x.std(0, ddof=1)
            c = shrink_cov(x, 0.5)
            a = c / np.mean(np.diag(c))
            fit = minimize(
                lambda w, a=a: w @ a @ w,
                np.ones(n) / n,
                jac=lambda w, a=a: 2 * a @ w,
                method="SLSQP",
                bounds=[(0, 1)] * n,
                constraints={"type": "eq", "fun": lambda w: w.sum() - 1},
                options={"ftol": 1e-11, "maxiter": 500},
            )
            ck(fit.success, "minimum variance")
            cluster = cut_tree(
                tree(x, "average"), n_clusters=int(np.ceil(np.sqrt(n)))
            ).ravel()
            ws = np.array(
                [
                    np.ones(n) / n,
                    (1 / sd) / (1 / sd).sum(),
                    equal(families[ids]),
                    equal(cluster),
                    fit.x,
                    erc(c)[0],
                    hrp(x, np.cov(x.T)),
                ]
            )
        w = np.zeros((7, 12))
        w[:, ids] = ws
        out.extend(w)
    out = np.array(out)
    ck(np.min(out) > -1e-12 and abs(out.sum(1) - 1).max() < 1e-8, "weights")
    return out, order


def segments(index):
    return np.split(index, np.flatnonzero(np.diff(index) > 1) + 1)


def batch(z, o, f):
    # Parallel fit-validation ledgers, one independent zero initial inventory per policy.
    nav = np.full(z.shape[1], 10000.0)
    q = np.zeros(z.shape[1:])
    out = []
    for t, w in enumerate(z):
        post = nav
        old = q * o[t]
        for _ in range(8):
            post = nav - 0.0005 * abs(w * post[:, None] - old).sum(1)
        q = w * post[:, None] / o[t]
        end = post + (q * (o[t + 1] - o[t] - f[t])).sum(1)
        if t == len(z) - 1:
            end -= 0.0005 * abs(q * o[t + 1]).sum(1)
        ck(end.min() > 0, "insolvent")
        out.append(end / nav - 1)
        nav = end
    return np.array(out)


def ranges(ix):
    return [[int(j[0]), int(j[-1]) + 1] for j in segments(ix)] if len(ix) else []


def expand(a):
    return np.concatenate([np.arange(i, j) for i, j in a])


def guard(n, hold):
    ok = np.ones(n, bool)
    for j in segments(np.sort(hold)):
        ok[max(0, j[0] - 98) : j[-1] + 99] = False
    return ok


def main():
    e.checkdisk()
    m = load("ALPHA_RETURN_MATRIX.npz")
    o, fc, S, ts, T = [
        m[n] for n in ["opens", "fund_unit", "signal_cov", "ts", "target"]
    ]
    R = m["net"].copy()
    R[-1] += m["standalone"][-1, :, 5] / m["standalone"][-2, :, 0]
    N = len(R)
    ck(m["observed"].all() and N == 1065, "coverage")
    logs = []
    folds = []

    def fit(train, test, tag, score=True):
        ck(not np.intersect1d(train, test).size, "leak")
        a, order = weights(R[train])
        results = []
        if score:
            for seg in segments(test):
                j, k = seg[0], seg[-1] + 1
                z = np.einsum("pi,tia->tpa", a, T[seg])
                results.append(batch(z, o[j : k + 1], fc[seg]))
        r = np.vstack(results) if score else None
        logs.append(
            {
                "id": tag,
                "train": ranges(train),
                "test": ranges(test),
                "order": order,
                "weight": a.tolist(),
                "validation_SR": sr(r).tolist() if score else None,
            }
        )
        return a, r

    def evaluate(name, train, test, validations, wf):
        scores = []
        for j, (u, v) in enumerate(validations):
            if len(u) < 120 or len(v) < 40:
                logs.append(
                    {
                        "id": name + "_" + str(j),
                        "train": ranges(u),
                        "test": ranges(v),
                        "blocked": "insufficient train or validation",
                    }
                )
                continue
            _, r = fit(u, v, name + "_" + str(j))
            scores.append(r)
        if not scores:
            folds.append(
                {
                    "id": name,
                    "blocked": "no inner folds",
                    "train": ranges(train),
                    "test": ranges(test),
                }
            )
            return
        joined = np.vstack(scores)
        rank = sr(joined)
        ck(np.isfinite(rank).all(), "inner variance")
        pick = int(np.argmax(rank))
        a, r = fit(train, test, name, True)
        ctrl = np.vstack(
            [
                batch(
                    np.stack([m[k + "_target"][seg] for k in ["EQ1", "EQ2"]], 1),
                    o[seg[0] : seg[-1] + 2],
                    fc[seg],
                )
                for seg in segments(test)
            ]
        )
        folds.append(
            {
                "id": name,
                "train": ranges(train),
                "test": ranges(test),
                "pick": keys[pick],
                "inner_SR": rank.tolist(),
                "outer_SR": sr(r[:, pick]),
                "control_SR": sr(ctrl).tolist(),
                "outer_all_reset_SR": sr(r).tolist(),
                "inner_splits": len(scores),
                "historical": True,
            }
        )
        if wf:
            w = np.vstack([a, a[pick]])
            alloc[test - 285] = w

    groups = np.array_split(np.arange(N), 6)
    alloc = np.full((780, 36, 12), np.nan)
    for j, b in enumerate(range(285, N, 130)):
        train = np.arange(b - 2)
        v = [(np.arange(k - 2), np.arange(k, k + 56)) for k in [b - 114, b - 58]]
        evaluate("W" + str(j), train, np.arange(b, b + 130), v, True)
        print("walk", j, flush=True)
    ck(np.isfinite(alloc).all(), "walk coverage")
    for x, y in combinations(range(6), 2):
        test = np.r_[groups[x], groups[y]]
        train = np.flatnonzero(guard(N, test))
        validations = []
        for u in groups:
            val = np.intersect1d(train, u)
            if len(val):
                validations.append(
                    (np.intersect1d(train, np.flatnonzero(guard(N, val))), val)
                )
        try:
            evaluate(f"C{x}{y}", train, test, validations, False)
        except ValueError as err:
            folds.append(
                {
                    "id": f"C{x}{y}",
                    "train": ranges(train),
                    "test": ranges(test),
                    "blocked": str(err),
                }
            )
        print("comb", x, y, flush=True)
    emit("FOLD_AUDIT.json", {"folds": folds, "keys": keys})
    emit(I / "fits.json", logs)
    emit(
        "FOLD_TRACE.json",
        [
            {k: v for k, v in x.items() if k != "weight"}
            | (
                {
                    "weight_sha256": __import__("hashlib")
                    .sha256(np.array(x["weight"]).tobytes())
                    .hexdigest()
                }
                if "weight" in x
                else {}
            )
            for x in logs
        ],
    )
    z = np.einsum("tpi,tia->tpa", alloc, T[285:])
    labels = keys + ["NESTED", "EQ1", "EQ2"]
    z = np.concatenate([z, m["EQ1_target"][285:, None], m["EQ2_target"][285:, None]], 1)
    px = o[285:]
    f = fc[285:]
    cov = S[285:]
    dates = ts[285:]
    main = []
    stress = []
    cache = {"alloc": alloc, "targets": z, "dates": dates}
    scopes = [
        ("base", 10, 0, 0),
        ("fee40", 40, 0, 0),
        ("slip3", 10, 0, 3),
        ("delay", 10, 1, 0),
    ]
    for mode, bp, lag, sl in scopes:
        rows = []
        for i, name in enumerate(labels):
            signal = z[:, i]
            w = signal if not lag else np.vstack([np.zeros(8), signal[:-1]])
            mat = cov if not lag else S[284:-1]
            a = run(w, px, f, mat, dates, bp, 10000, 0, sl)
            ck(a[:, 7].max() <= 0.060000001 and a[:, 6].max() <= 1.000000001, "caps")
            met = e.metrics(a, 10000, dates, px)
            row = dict(model=name, scope=mode, **met)
            if mode == "base":
                if i < 36:
                    part = alloc[:, i, :, None] * T[285:]
                    decomp = lines(part, a, px, f)
                    for n, x in decomp.items():
                        cache[name + "_" + n] = x
                main.append(row)
            stress.append(row)
            rows.append(a)
        cache[mode] = np.stack(rows, 1)
        print(mode, flush=True)
    ck(abs(batch(z, px, f) - cache["base"][:, :, 1]).max() < 1e-11, "batch")
    table("PORTFOLIO_STACKING_COMPARISONS.csv", main)
    table("COST_STRESS.csv", stress)
    save("stack.npz", **cache)
    print("complete", len(logs), len(folds), sha(I / "stack.npz"))


if __name__ == "__main__":
    main()
