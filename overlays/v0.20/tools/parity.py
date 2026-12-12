"""Replay old policies before scoring. Counterfactuals here change arithmetic only, never strategy."""

from shared import *
import gzip, numpy as np
from c12_portfolio import stats
from c12b_execution import band_replay
from c7_replay_v11 import CASES, FAM
from independent_v11 import interval_replay


def run(out):
    data, (W, O, fc, S, st, *_) = inputs()
    with gzip.open(B / "results/C12B_execution/execution_daily.json.gz") as f:
        old = json.load(f)
    cells = []
    for bp, lag in CASES:
        c = f"{bp}bp_lag{lag}"
        with gzip.open(B / "results/C7_full" / f"{c}.json.gz") as f:
            ref = json.load(f)["ledger"]
        for k in ["EQ1", "EQ2", "FAM_EW", "T30"]:
            x = interval_replay(O, fc, W[k], st, bp, lag, S)
            for policy in (["base"] if k == "T30" else ["base", "band"]):
                if policy == "band":
                    x = band_replay(W[k], O, fc, S, st, bp, lag)[0]
                y = np.asarray((old[c] if policy == "band" else ref)[k])
                diff = abs(x - y)
                check(
                    np.all(diff <= 1e-6 + 1e-9 * abs(y)) and diff[:, 1].max() < 1e-12,
                    "legacy parity",
                )
                cells.append(
                    dict(
                        case=c,
                        name=k,
                        policy=policy,
                        fields=x.size,
                        max_abs=diff.max(),
                        max_return=diff[:, 1].max(),
                    )
                )
    w = W["FAM_EW"]
    a = np.asarray(old["0bp_lag0"]["FAM_EW"])
    ref = stats(a)["cagr"]
    h = np.stack([W[k] for k in FAM])
    idx = np.argwhere(
        (abs(w) < 1e-14)
        & (np.max(abs(h), axis=0) > 1e-10)
        & (np.arange(len(w))[:, None] >= st)
    )
    print("cancellation count", len(idx), flush=True)
    changes = []
    for t, i in idx:
        # Only a small, same-sign prior position could trigger the keep rule.
        if abs(w[t - 1, i]) > 0.011:
            continue
        for value in [-1e-19, 0.0, 1e-19]:
            if np.sign(value) == np.sign(w[t, i]):
                continue
            u = w.copy()
            u[t, i] = value
            b = band_replay(u, O, fc, S, st, 0, 0)[0]
            delta = stats(b)["cagr"] - ref
            if abs(delta) > 1e-10:
                changes.append(
                    dict(
                        index=int(t - st),
                        asset_index=int(i),
                        old_sign=int(np.sign(w[t, i])),
                        sign=int(np.sign(value)),
                        delta_pp=delta,
                        first_change=int(
                            np.flatnonzero(abs(b[:, 1] - a[:, 1]) > 1e-12)[0]
                        ),
                    )
                )
                print(changes[-1], flush=True)
    dump(
        out / "parity.json",
        dict(
            cells=cells,
            legacy_CAGR=ref,
            zero_cancellation_sites=len(idx),
            mechanical_sensitivities=changes,
            reported_magnitude_pp=0.0014570696548643625,
            original_js_trace="unavailable",
        ),
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
