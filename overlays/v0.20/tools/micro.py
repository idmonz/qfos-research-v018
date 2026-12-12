"""Non-directional, nonoverlapping state forecasts. Never use transaction-clock panels as live information."""

from shared import *
from wire import read
import numpy as np, pandas as pd
from c12_portfolio import holm


def blocks(x, size, rng):
    n = len(x)
    size = min(size, n)
    k = (n + size - 1) // size
    sums = np.r_[0, np.cumsum(np.r_[x, x[:size]])]
    idx = rng.integers(0, n, (999, k))
    bs = (sums[idx + size] - sums[idx]).sum(1) / (k * size)
    return [
        *np.percentile(bs, [2.5, 97.5]),
        (1 + sum(abs(bs - x.mean()) >= abs(x.mean()))) / 1000,
    ]


def predict(X, y, tr, te):
    u = X[tr]
    a = u.mean(0)
    s = np.maximum(1e-10, u.std(0))
    u = (u - a) / s
    beta = np.linalg.solve(
        u.T @ u + len(u) * 0.01 * np.eye(u.shape[1]), u.T @ (y[tr] - y[tr].mean())
    )
    return y[tr].mean() + (X[te] - a) / s @ beta


def sums(x, i):
    return np.diff(np.r_[0, np.cumsum(x)][i])


def panel(book, tr, h, key, first, last, rng):
    t = np.arange(first, last + 1, h)
    clock = book[key].to_numpy()
    tc = tr[key].to_numpy()
    check(min(np.diff(clock)) >= 0 and min(np.diff(tc)) >= 0, "order")
    i = clock.searchsorted(t)
    j = tc.searchsorted(t)
    valid = (i > 0) & (t - clock[np.maximum(i - 1, 0)] <= 1000)
    ok = valid[2:] & valid[1:-1] & valid[:-2]
    get = lambda k: book[k].to_numpy()[np.maximum(i - 1, 0)].astype(float)
    mid = (get("ask") + get("bid")) / 2
    dep = get("b20") + get("a20")
    z = np.log(dep)
    r = np.diff(np.log(mid))
    state = [
        z[1:],
        ((get("ask") - get("bid")) / mid)[1:],
        (get("b1") / dep)[1:],
        (get("a1") / dep)[1:],
    ]
    for n in ["1", "5", "10", "20"]:
        b = get("b" + n)
        a = get("a" + n)
        state.extend([np.log(a + b)[1:], ((b - a) / (b + a))[1:]])
    state.extend([np.abs(r), sums(tr.q.notna().values.astype(int), j) / h])
    f = [sums(book[k].values, i) for k in ["ofiN", "f5", "f10", "f20"]]
    Q = tr.q.fillna(0).values
    buy = sums(Q * np.where(tr.maker, -1, 1), j)
    total = sums(Q, j)
    f.extend(
        [
            buy / np.maximum(total, 1),
            np.minimum(0, np.diff(np.log(get("b20")))),
            np.minimum(0, np.diff(np.log(get("a20")))),
            np.maximum(0, np.diff(z)),
        ]
    )
    make = lambda arr: np.column_stack(arr)[:-1]
    s = make(state)
    flow = make(f)
    lag = make([r])
    y = z[2:]
    base = z[1:-1]
    return t[1:-1], ok, y, base, s, flow, lag


def tca(book, first, last, d):
    clock = book.av.values
    t = np.arange(first, last - 2000, 1000)
    idx = [clock.searchsorted(t + dt) - 1 for dt in (0, 100, 1100)]
    ok = np.logical_and.reduce(
        [(i >= 0) & (t + dt - clock[i] <= 1000) for i, dt in zip(idx, (0, 100, 1100))]
    )
    base, exe, after = [book.iloc[i[ok]] for i in idx]
    midpoint = lambda x: (x.bid.values + x.ask.values) / 200
    rows = []
    for side, sign in [("a", 1), ("b", -1)]:
        need = np.full(len(exe), 100)
        cost = np.zeros(len(exe))
        for k in range(5):
            size = np.minimum(need, exe[f"{side}v{k}"].values)
            need -= size
            cost += size * exe[f"{side}p{k}"].values / 100
        px = cost / (100 - need)
        rows.append(
            pd.DataFrame(
                dict(
                    t=t[ok],
                    side=side,
                    fill=1 - need / 100,
                    walk_incl_halfspread=sign * (px / midpoint(exe) - 1) * 1e4,
                    arrival_cost_bp=sign * (px / midpoint(base) - 1) * 1e4 + 5,
                    markout_net_bp=sign * (midpoint(after) / px - 1) * 1e4 - 5,
                )
            )
        )
    x = pd.concat(rows)
    x.to_parquet(d / "tca.parquet", index=False)
    return dict(
        attempts=len(t) * 2,
        usable=len(x),
        partial=int((x.fill < 1).sum()),
        means=x.drop(columns=["side", "t"]).mean().to_dict(),
    )


def run(d, out):
    cfg = load(P / "design.json")
    rng = np.random.default_rng(cfg["seed"])
    info = load(d / "wire.json")
    check(
        info["market_field_mismatches"]
        == info["missing_ids"]
        == info["agg_qty_diff_groups"]
        == 0
        and info["classes"] == {"MARKET": 675572, "NA00": 1987},
        "wire gate",
    )
    book = read(d, "depth")
    tr = read(d, "trades")
    first = info["first"]
    last = first + 60000 * info["minutes"]
    rows = []
    blocked = []
    for key in cfg["micro"]["clocks"]:
        for h in cfg["micro"]["horizons_ms"]:
            t, ok, y, base, s, f, r = panel(book, tr, h, key, first, last, rng)
            ix = np.arange(len(y))
            folds = [
                (
                    (ix < int(len(y) * k / 5) - 2) & ok,
                    (ix >= int(len(y) * k / 5)) & (ix < int(len(y) * (k + 1) / 5)) & ok,
                )
                for k in [2, 3, 4]
            ]
            name = f"{key}_{h}"
            if ok.sum() < 240 or any(te.sum() < 30 for _, te in folds):
                blocked.append(dict(cell=name, valid=int(ok.sum()), reason="power"))
                continue
            trace = []
            for fold, (train, test) in enumerate(folds):
                check(t[train].max() + h < t[test].min() - h, "purge")
                X = np.c_[s, r]
                perm = f.copy()
                roll = f.copy()
                for mask in (train, test):
                    perm[mask] = rng.permutation(f[mask])
                    roll[mask] = np.roll(f[mask], 10, axis=0)
                preds = {"persistence": base[test]}
                for label, u in [
                    ("state", s),
                    ("lag", X),
                    ("OFI", np.c_[X, f[:, 0]]),
                    ("MLOFI", np.c_[X, f[:, :4]]),
                    ("full", np.c_[X, f]),
                    ("shuffled", np.c_[X, perm]),
                    ("block", np.c_[X, roll]),
                ]:
                    preds[label] = predict(u, y, train, test)
                trace.append(
                    pd.DataFrame(dict(time=t[test], fold=fold, label=y[test], **preds))
                )
            a = pd.concat(trace, ignore_index=True)
            a.to_parquet(d / f"pred_{name}.parquet", index=False)
            loss = (a[list(preds)].values - a.label.values[:, None]) ** 2
            for j, k in enumerate(preds):
                delta = loss[:, 1] - loss[:, j]
                size = max(5, int(np.ceil(60000 / h)))
                lo, hi, p = blocks(delta, size, rng)
                rows.append(
                    dict(
                        clock=key,
                        h_ms=h,
                        model=k,
                        grid=len(t),
                        valid=ok.sum(),
                        test=len(delta),
                        mse=loss[:, j].mean(),
                        gain_vs_state=delta.mean(),
                        ci_low=lo,
                        ci_high=hi,
                        p=p,
                        positive_folds=sum(
                            delta[a.fold == n].mean() > 0 for n in range(3)
                        ),
                    )
                )
    x = pd.DataFrame(rows)
    x["holm"] = holm(x.p)
    x.to_csv(out / "micro.csv", index=False)
    dump(
        out / "micro_gate.json",
        dict(
            blocked=blocked,
            tca=tca(book, first, last, d),
            L3="BLOCKED_CLOCK_POWER",
            calendar_days=1,
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
