"""Counterfactual explanation for the reported magnitude. Never used for eligibility or weights."""

from shared import *
from c12b_execution import band_replay
from c12_portfolio import stats
import numpy as np


def audit(d):
    data, (W, O, F, S, st, *_) = inputs()
    w = W["FAM_EW"]
    alt = w.copy()
    sites = load(d / "parity.json")["mechanical_sensitivities"]
    for s in sites:
        i = st + s["index"]
        j = s["asset_index"]
        if s["sign"] <= 0:
            alt[i, j] = (
                0 if s["sign"] == 0 else -np.spacing(abs(W["F_TREND"][i, j])) / 5
            )
    orig, new = [band_replay(x, O, F, S, st, 0, 0)[0] for x in [w, alt]]
    delta = stats(new)["cagr"] - stats(orig)["cagr"]
    diff = abs(abs(delta) - 0.0014570696548643625)
    dump(
        d / "cancel.json",
        dict(
            reported_magnitude_reproduced=bool(diff < 1e-11),
            delta_pp=delta,
            error=diff,
            max_weight_perturbation=abs(w - alt).max(),
            affected_returns=int((abs(new[:, 1] - orig[:, 1]) > 1e-12).sum()),
            sites=int((w != alt).sum()),
            interpretation="Necessary branch sensitivity demonstrated on frozen targets. Original JS unavailable. No tolerance or legacy rule changed.",
        ),
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
