"""Original v13/v14 loaders, no registration, network or active account."""

from sources import *
import pandas as pd


def signal_check(f, out):
    c = f.close.to_numpy()
    vals = f.volume.to_numpy()
    vw = np.full(len(c), np.nan)
    for k in range(23, len(c)):
        block = slice(k - 23, k + 1)
        vw[k] = np.average(c[block], weights=vals[block])
    ema = pd.Series(c).ewm(span=24, adjust=False).mean()
    basis = ((vw + ema) / 2).ewm(span=14, adjust=False).mean().values
    high = f.high.to_numpy()
    low = f.low.to_numpy()
    tr = np.array(
        [
            max(high[k], c[k - 1] if k else c[0]) - min(low[k], c[k - 1] if k else c[0])
            for k in range(len(c))
        ]
    )
    atr = np.full(len(c), np.nan)
    atr[13] = tr[:14].mean()
    for k in range(14, len(c)):
        atr[k] = (13 * atr[k - 1] + tr[k]) / 14
    check(
        np.allclose(basis, out.basis, equal_nan=True)
        and np.allclose(atr, out.atr, equal_nan=True),
        "VWB values",
    )
    hi, lo = basis + atr, basis - atr
    check(
        np.array_equal(out.buy[1:], (c[1:] > hi[1:]) & (c[:-1] <= hi[:-1]))
        and np.array_equal(out.sell[1:], (c[1:] < lo[1:]) & (c[:-1] >= lo[:-1])),
        "VWB state",
    )


def run_native(i):
    verify()
    root = private / f"src{13 + i}"
    h = source_arm(i)
    sp = specification(i)
    dep = "src/validation/robustness.py"
    obj = blob("quant", h, dep)
    put(root / dep, obj)
    sc = "scripts/alpha_lifecycle_v8.py"
    bb = blob("quant", h, sc)
    put(root / sc, bb)
    sys.path[:0] = [str(root / "src"), str(root)]
    import profit_recovery_v12 as core

    frames = {}
    for sym, v in sp["source_binding"]["outputs"].items():
        p = quant / v["path"]
        check(sha(p) == v["sha256"], "frame")
        f = pd.read_csv(p)
        check(
            len(f) == 1188
            and f["at"].min() == 1633046400000
            and f["at"].max() == 1735603200000
            and (np.diff(f["at"]) == 86400000).all()
            and not f.isna().any().any(),
            "grid",
        )
        frames[sym] = f.set_index(pd.to_datetime(f["at"], unit="ms", utc=True))
    n = core.instruments(load(quant / sp["source_binding"]["native_metadata"]["path"]))
    old = load(quant / f"artifacts/profit_v{13 + i}/FULL_LEDGER.json")
    books = {}
    audit = {}
    metrics = {}
    if i == 0:
        import profit_v13 as arm

        signals = arm.control_signals(frames, core.features(frames))
        orig = load(quant / "artifacts/profit_recovery_v12/FULL_LEDGER.json")["W1"]
        cases = ["W1", "C_GROSS", "C_RISK"]
    else:
        import profit_v14 as arm

        signals = {sym: arm.vwb(f) for sym, f in frames.items()}
        for sym, f in frames.items():
            signal_check(f, signals[sym])
        cases = ["PRIMARY", "GROSS_CONTROL", "RISK_CONTROL", "BUY_HOLD"]
    for case in cases:
        for mode in (
            ["PRIMARY", "FEE2", "FEE3", "LAG1"] if case == cases[0] else ["PRIMARY"]
        ):
            if i:
                key = case if mode == "PRIMARY" else mode
                met, b = arm.simulate(frames, n, signals, key)
                expected = old[key]
            else:
                key = case + "." + mode
                met, b = arm.simulate(frames, n, signals, case, mode)
                expected = orig[mode] if case == "W1" else old[key]
            check(
                len(b["daily"]) == len(expected["daily"]) == 1096
                and b["events"] == expected["events"]
                and b["trades"] == expected["trades"],
                "trade ledger " + key,
            )
            check(
                all(
                    all(r[k] == v for k, v in o.items())
                    for r, o in zip(b["daily"], expected["daily"], strict=True)
                ),
                "daily " + key,
            )
            if i or case != "W1":
                check(b == expected, "book " + key)
            audit[key] = dict(
                events=len(b["events"]),
                fills=len(b["trades"]),
                days=len(b["daily"]),
                sha256=digest(canon(b)),
                source=h,
            )
            books[key] = b
            metrics[key] = met
    uid = ["U05", "U03B"][i]
    save(private / (uid + "_books.json"), books)
    save(private / (uid + "_metrics.json"), metrics)
    save(
        private / (uid + "_audit.json"),
        dict(
            books=audit,
            supplement=dict(
                path=dep, sha256=digest(obj), other={sc: digest(bb)}, commit=h
            ),
            status="PASS",
        ),
    )
    print(uid, list(audit))


if __name__ == "__main__":
    run_native(int(sys.argv[1]))
