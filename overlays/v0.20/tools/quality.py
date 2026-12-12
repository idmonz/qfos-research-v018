"""Supplementary QA and descriptive, non-directional top-20 replenishment. No refit."""

from shared import *
from wire import read
import numpy as np, pandas as pd


def run(d, out):
    info = load(d / "wire.json")
    dep = read(d, "depth")
    tr = read(d, "trades")
    s = [
        r
        for f in sorted((d / "rebuilt").glob("M3_STATE_1M.*.json"))
        for r in load(f)["rows"]
    ]
    f = load(d / "rebuilt/F2_PIT_15M.00000.json")["rows"]
    delay = [(r["available_at_ms"] - r["close_time_ms"] - 1) / 60000 for r in f]
    im = lambda n: np.array([float(x["imbalance_1_5_10_20"][str(n)]) for x in s])
    check(sum(np.sign(im(1)) != np.sign(im(20))) == 17 and min(delay) > 15, "C15A")
    check(
        abs(info["pilot"]["root"]["norm"] * 2 + 20.751699106814687) < 1e-10, "C15B norm"
    )
    check(abs(info["pilot"]["root"]["ofi_BTC"] + 113.262) < 1e-10, "C15B")
    t = dep.av.to_numpy()
    start = info["first"]
    stop = start + 239 * 60000
    # First >=50% depletion within side, refractory period 5s, no crossed clocks, no censored full observation.
    events = []
    for side in ["b20", "a20"]:
        x = dep[side].values
        last = -1
        for i in np.flatnonzero(2 * x[1:] <= x[:-1]) + 1:
            if t[i] < max(start, last + 5000) or t[i] + 5000 >= stop:
                continue
            j = np.searchsorted(t, t[i] + 5000, side="right")
            last = t[i]
            if t[i] - t[i - 1] > 1000 or np.diff(t[i : j + 1]).max(initial=0) > 1000:
                continue
            r = np.flatnonzero(x[i + 1 : j] >= x[i - 1])
            ms = t[i + 1 + r[0]] - t[i] if len(r) else 5001
            events.append(dict(side=side, available=int(t[i]), recovery_ms=int(ms)))
    ev = pd.DataFrame(events)
    ev.to_parquet(d / "recovery.parquet", index=False)
    hazard = {}
    for side, a in ev.groupby("side"):
        hazard[side] = {}
        prev = -1
        for h in [100, 1000, 5000]:
            risk = a.recovery_ms > prev
            hazard[side][str(h)] = {
                "at_risk": int(risk.sum()),
                "recovered": int((risk & (a.recovery_ms <= h)).sum()),
            }
            prev = h
    # Full population masks, including partial first/last minutes.
    cut = t.searchsorted(tr.av, side="right") - 1
    valid = (cut >= 0) & (tr.av.values >= start) & (tr.av.values < stop)
    marker = tr.cls == "NA00"
    x = (dep.b20 + dep.a20).to_numpy()
    med = np.median(x)
    regime = np.where(~valid, "fringe", np.where(x[cut] < med, "thin", "deep"))
    dump(
        out / "quality_extra.json",
        dict(
            C15A_sign_disagree=17,
            F2_delay_min=[min(delay), float(np.median(delay)), max(delay)],
            next_15m=0,
            C15B_normalized_OFI_using_mean_depth=2 * info["pilot"]["root"]["norm"],
            bad_market=0,
            unknown=0,
            marker_regime_counts=pd.Series(regime[marker]).value_counts().to_dict(),
            rx_minus_E_above_1s=dict(
                trade=int(((tr.rx - tr.E) > 1000).sum()),
                book=int(((dep.rx - dep.E) > 1000).sum()),
            ),
            recovery_hazard=hazard,
            days_in_state_model=1,
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
