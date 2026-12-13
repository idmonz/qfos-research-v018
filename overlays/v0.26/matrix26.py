"""Same-calendar accounting. All matrices are derived returns, never source prices."""

from common26 import D, load, b, check, np, table, emit, DAY, sha
from itertools import combinations
import datetime as dt

S = D.parent / "v0.24.1"


def main():
    import ast

    path = S / "breadth.py"
    check(sha(path) == b.read(S / "SHA256.json")["breadth.py"], "pinned")
    funcs = [
        n
        for n in ast.parse(path.read_bytes()).body
        if isinstance(n, ast.FunctionDef)
        and n.name in ["rank", "breadth", "dd", "pair"]
    ]
    env = {"np": np}
    exec(compile(ast.Module(funcs, []), "breadth", "exec"), env)
    m = b.load("market.npz")
    pairs = []
    reports = {}
    totals = []
    registry = []
    old = b.load("books.npz")
    new = load("ledger.npz")
    micro = b.load("m3books.npz")
    for label, data, ts, keys, fams in [
        (
            "Q25",
            old,
            old["ts"],
            "BASIS LOCAL PREMIUM PINE FLOW PASSIVE GRID VOL CASH",
            "carry carry basis reversion flow inventory inventory vol cash",
        ),
        (
            "Q26",
            new,
            new["t"][::24],
            "ALWAYS GATE VENUE INVERSE MEMORY MEMFLOW",
            "carry carry carry carry trend trend",
        ),
        ("Q25M3", micro, micro["ts"], "M3FLOW MM", "flow maker"),
    ]:
        keys = keys.split()
        fams = fams.split()
        n = len(ts) - 1
        dates = [
            (dt.date(1970, 1, 1) + dt.timedelta(days=int(t // DAY))).isoformat()
            for t in ts[:-1]
        ]
        if label == "Q25M3":
            data = {
                **data,
                **{k: micro["ZERO_" + k] for k in keys},
                **{k: micro[k + "_REF"] for k in ("EQ1", "EQ2")},
            }
        names = ["EQ1", "EQ2"] + keys
        r = np.array([data[k][0, :, 1] for k in names]).T
        check(r.shape == (n, len(names)) and np.isfinite(r).all(), "alignment")
        rows = [dict(UTC=d, **dict(zip(names, x))) for d, x in zip(dates, r)]
        table(label + "_STANDALONE.csv", rows)
        start = 31
        if label == "Q25M3":
            # Quote-window conditional diagnostics only. Same calendar public BTC open returns from C8.
            from base25 import B, sys

            sys.path.insert(0, str(B / "parent/package/code"))
            from dataset_v11 import verify

            raw, _ = verify(B / "parent/package/datasets/C8/perp")
            o = np.array(
                [
                    [dict((v[0], v[1]) for v in j["perp"])[t] for t in ts]
                    for j in raw.values()
                ]
            ).T
        else:
            o = m["open8"][start : start + n + 1]
        f = np.diff(o, axis=0) / o[:-1]
        x = np.c_[np.ones(n), f[:, 0], f[:, 1:].mean(1) - f[:, 0]]
        resid = r - x @ np.linalg.lstsq(x, r, rcond=None)[0]
        down = f.mean(1) < 0
        under = env["dd"](r)
        for j, k in combinations(range(len(names)), 2):
            both = under[:, j] & under[:, k]
            either = under[:, j] | under[:, k]
            pairs.append(
                dict(
                    period=label,
                    left=names[j],
                    right=names[k],
                    corr=env["pair"](r[:, j], r[:, k]),
                    residual=env["pair"](resid[:, j], resid[:, k]),
                    downside=env["pair"](r[down, j], r[down, k]),
                    dd_jaccard=both.sum() / either.sum() if either.any() else None,
                )
            )
        groups = sorted(set(fams))
        grouped = np.column_stack(
            [r[:, 2:][:, np.array(fams) == k].mean(1) for k in groups]
        )
        reports[label] = dict(
            standalone=env["breadth"](r[:, 2:], keys),
            grouped=env["breadth"](grouped, groups),
            n=n,
        )
        integ = [dict(UTC=d) for d in dates]
        for k, fam in zip(keys, fams):
            registry.append(
                dict(
                    model=label + "_" + k,
                    period=label,
                    days=n,
                    mechanism=fam,
                    role="conditional"
                    if label == "Q25M3"
                    else "capital"
                    if k in ["CASH", "INVERSE"]
                    else "hedge"
                    if k == "VOL"
                    else "reference"
                    if k in ["PASSIVE", "LOCAL", "MEMORY", "ALWAYS"]
                    else "return",
                    authority=0,
                )
            )
            for eq in ["EQ1", "EQ2"]:
                name = eq + "_" + k
                y = data[name][0]
                if label == "Q25M3":
                    ref = data[eq][0][:, [2, 3, 4, 6]] * 0.875
                else:
                    ref = data[eq + ("_RESERVE" if k == "CASH" else "_IDLE")][0][
                        :, [2, 3, 4, 6]
                    ]
                pre = np.r_[10000, y[:-1, 0]]
                base = (ref[:, 0] + ref[:, 1] - ref[:, 2] + ref[:, 3]) / pre
                fee = y[:, 4] - ref[:, 2]
                inc = (
                    y[:, 2]
                    + y[:, 3]
                    + y[:, 6]
                    - ref[:, 0]
                    - ref[:, 1]
                    - ref[:, 3]
                    - fee
                ) / pre
                check(np.max(abs(base + inc - y[:, 1])) < 1e-10, name)
                for row, v, w in zip(integ, base, inc):
                    row[name + "_baseline"] = v
                    row[name + "_increment"] = w
                totals.append(
                    dict(
                        period=label,
                        account=name,
                        integrated_fee=y[:, 4].sum(),
                        delta_fee=sum(fee),
                        embedded_offset=sum(y[:, 8]),
                        increment_pnl=sum(inc * pre),
                        increment_risk=np.cov(inc, y[:, 1])[0, 1]
                        / np.var(y[:, 1], ddof=1),
                    )
                )
        table(label + "_CONTRIBUTIONS.csv", integ)
    emit("BREADTH.json", reports)
    table("CORRELATION.csv", pairs)
    table("ATTRIBUTION.csv", totals)
    table("REGISTRY.csv", registry)


if __name__ == "__main__":
    main()
