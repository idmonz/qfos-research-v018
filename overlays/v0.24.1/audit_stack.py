"""Independently solve trades for all policies, using the original millisecond event tape."""

import csv
from bisect import bisect_left

from matrix import (
    REG,
    D,
    I,
    canon,
    ck,
    digest,
    e,
    emit,
    load,
    np,
    publish,
    read,
    reg,
    sha,
)
from stack import expand, keys


def reconstruct(z, book, o, carry, rate):
    nav = np.full(z.shape[1], 10000.0)
    q = np.zeros(z.shape[1:])
    worst = np.zeros(5)
    for j, w in enumerate(z):
        p = o[j]
        marked = q * p
        post = nav
        for _ in range(10):
            direction = np.sign(w * post[:, None] - marked)
            post = (nav + rate * (marked * direction).sum(1)) / (
                1 + rate * (w * direction).sum(1)
            )
            if np.array_equal(direction, np.sign(w * post[:, None] - marked)):
                break
        else:
            raise ValueError("fee active set")
        new = w * post[:, None] / p
        fee = rate * abs((new - q) * p).sum(1)
        if j == len(z) - 1:
            fee += rate * abs(new * o[-1]).sum(1)
        fund = -(new * carry[j]).sum(1)
        price = (new * (o[j + 1] - p)).sum(1)
        nav = nav + price + fund - fee
        a = book[j]
        worst = np.maximum(
            worst,
            [
                abs(nav - a[:, 0]).max(),
                abs(fund - a[:, 3]).max(),
                abs(price - a[:, 2]).max(),
                abs(fee - a[:, 4] - a[:, 5] - a[:, 18]).max(),
                abs(new - a[:, 9:17]).max(),
            ],
        )
        q = new
    ck(max(worst) < 1e-7 and worst[-1] < 1e-9, str(worst))
    return worst.tolist()


def audit():
    m = load("ALPHA_RETURN_MATRIX.npz")
    a = load("stack.npz")
    data, _, O, _, _, t, ts = e.dataset()
    ck(np.array_equal(O[t:], m["opens"]) and np.array_equal(ts, m["ts"]), "open")
    raw = np.zeros((1065, 8))
    ticks = ts.tolist()
    count = 0
    for j, market in enumerate(data.values()):
        for time, rate, mark in market["f"]:
            k = bisect_left(ticks, time) - 1
            if 0 <= k < 1065:
                raw[k, j] += rate * mark
                count += 1
    ck(
        count == 25560 and np.allclose(raw, m["fund_unit"], rtol=0, atol=1e-12),
        "raw events",
    )
    out = {"standalone": reconstruct(m["target"], m["standalone"], O[t:], raw, 0.0005)}
    baseline = [
        "EQ1",
        "EQ2",
        "L",
        "A",
        "EQ1_ADD_L",
        "EQ2_ADD_L",
        "EQ1_REPLACE_L",
        "EQ2_REPLACE_L",
    ]
    out["historical"] = reconstruct(
        np.stack([m[k + "_target"] for k in baseline], 1),
        np.stack([m[k] for k in baseline], 1),
        O[t:],
        raw,
        0.0005,
    )
    z = a["targets"]
    for mode, rate in [
        ("base", 0.0005),
        ("fee40", 0.002),
        ("slip3", 0.0008),
        ("delay", 0.0005),
    ]:
        w = np.concatenate([z[:1] * 0, z[:-1]]) if mode == "delay" else z
        out[mode] = reconstruct(w, a[mode], O[t + 285 :], raw[285:], rate)
    fits = read(I / "fits.json")
    outer = read(D / "FOLD_AUDIT.json")["folds"]
    traces = read(D / "FOLD_TRACE.json")
    passed = 0
    for r, v in zip(fits, traces, strict=True):
        train, test = expand(r["train"]), expand(r["test"])
        ck(np.intersect1d(train, test).size == 0, "fold crossover")
        if r["id"].startswith("W"):
            ck(max(train) + 2 < min(test), "clock")
        else:
            ck(abs(train[:, None] - test[None, :]).min() > 98, "buffer")
        if "blocked" in r:
            continue
        w = np.array(r["weight"])
        ck(digest(w.tobytes()) == v["weight_sha256"], "fit")
        ck(np.allclose(w.sum(1), 1) and w.min() >= -1e-12, "long only")
        for j, n in enumerate(reg["stages"]):
            ck(np.all(abs(w[j * 7 : (j + 1) * 7, r["order"][n:]]) < 1e-12), "stage")
        passed += 1
    for f in outer:
        if "blocked" in f:
            continue
        fit = next(r for r in fits if r["id"] == f["id"])
        train = expand(f["train"])
        for r in fits:
            if r["id"].startswith(f["id"] + "_"):
                ck(
                    np.isin(expand(r["train"]), train).all()
                    and np.isin(expand(r["test"]), train).all(),
                    "inner containment",
                )
        ck(keys[np.argmax(f["inner_SR"])] == f["pick"], "selector")
        if f["id"].startswith("W"):
            ix = expand(f["test"]) - 285
            ck(
                np.all(a["alloc"][ix, :35] == np.array(fit["weight"]))
                and np.all(
                    a["alloc"][ix, 35] == np.array(fit["weight"][keys.index(f["pick"])])
                ),
                "outer reuse",
            )
    ck(
        np.allclose(
            np.einsum("tki,tim->tkm", a["alloc"], m["target"][285:]),
            z[:, :36],
            atol=1e-12,
            rtol=0,
        ),
        "alloc",
    )
    return {
        "max_errors_nav_funding_price_cost_quantity": out,
        "events": count,
        "paths": 172,
        "folds": len(outer),
        "fitted": passed,
        "blocked_inner": len(fits) - passed,
        "tapes": {
            n: sha(I / n)
            for n in [
                "ALPHA_RETURN_MATRIX.npz",
                "stack.npz",
                "fits.json",
                "ROLLING_CORRELATIONS.npz",
            ]
        },
        "scope": "Separate signed fee equation, raw event assignment and sleeve totals. Shared frozen candidate signals, independent replay is a software check only.",
    }


def ledger():
    records = []
    prev = reg["prior_tail"]

    def record(model, kind, result):
        nonlocal prev
        b = canon(
            {
                "model": model,
                "kind": kind,
                "seq": len(records) + 1,
                "previous": prev,
                "registration": REG,
                "authority": 0,
                "result": result,
            }
        )
        records.append(b)
        prev = digest(b)

    for x in reg["names"]:
        record(x, "standalone_audit", "DESCRIPTIVE")
    for x in [
        "EQ1",
        "EQ2",
        "L",
        "A",
        "EQ1_ADD_L",
        "EQ2_ADD_L",
        "EQ1_REPLACE_L",
        "EQ2_REPLACE_L",
    ]:
        record(x, "parent", "EXACT")
    for x in ["EQ1", "EQ2"]:
        record(x, "C10_channels", "32 fixed path subsets")
    for x in read(D / "FOLD_TRACE.json"):
        record(
            x["id"],
            "training_or_outer_fold",
            {
                "status": x.get("blocked", "FITTED"),
                "row_sha": digest(canon(x)),
                "attempts": 0 if "blocked" in x else 35,
            },
        )
    for x in read(D / "FOLD_AUDIT.json")["folds"]:
        record(x["id"], "nested_selection", x.get("pick", x.get("blocked")))
    for x in csv.DictReader((D / "COST_STRESS.csv").open()):
        record(x["model"], "account", {"scope": x["scope"], "digest": digest(canon(x))})
    for k, v in read(D / "PORTFOLIO_LEVEL_STATISTICAL_REVIEW.json").items():
        record(
            k,
            "Diversification Alpha",
            {"failed": v["failed_gates"], "passed": v["pass"]},
        )
    for k in ["global_DSR", "global_CSCV_PBO", "global_Harvey_Liu"]:
        record(k, "blocked", "unidentified global selection universe")
    record("future", "blocked", "0 independent days")
    record(
        "L_A_double_cap",
        "implementation_stop",
        "roundoff on redundant second cap; original frozen inputs restored before evaluation",
    )
    publish(D / "Q24S_LOCAL_TRIAL_LEDGER.jsonl", b"\n".join(records) + b"\n")
    return len(records), prev


if __name__ == "__main__":
    report = audit()
    report["rows"], report["tail"] = ledger()
    emit("INDEPENDENT_ACCOUNTING.json", report)
    print(report)
