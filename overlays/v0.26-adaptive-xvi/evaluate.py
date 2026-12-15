"""QFOS XVI_ROLE_DIAGNOSTIC_V1: consumed daily P&L, not an execution simulator.

python -B evaluate.py /path/to/QFOS_XVI_Adaptive_Alpha_Research.zip /new/output
No raw tape, orders, positions, T0, operational authority, or alpha promotion.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd


ZIP_SHA = "9d3ecbb1fa60667a80dc51f4dfd970984da4cef351f8fd2eb7ce3d982aa2dc48"
TAPE_SHA = "82977732e6da32f4943d52aaf081d71842ed0038dbe538bebfe56e9109932f47"
START, WIN, LAG, STEP = 181, 90, 2, 14
NAV, CHARGE = 10_000.0, 1_000.0 * 0.001
DRAWS, SEED = 9_999, 1614
BASKETS = {
    "3WAY": ["ETF_EW", "PERP_RES_MOM", "PERP_LOWIDIO"],
    "4WAY": ["ETF_EW", "GOLD_RESET", "PERP_RES_MOM", "PERP_LOWIDIO"],
}
POLICIES = ("STATIC", "GATE", "RETURN_TILT", "ROLE_TILT")


def check(cond, what):
    if not cond:
        raise ValueError(what)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def near(a, b):
    np.testing.assert_allclose(a, b, rtol=0, atol=1e-9, equal_nan=False)


def load(package):
    raw = Path(package).read_bytes()
    check(sha(raw) == ZIP_SHA, "wrong archive: do not substitute another vintage")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        hashes = json.loads(z.read("SHA256.json"))
        check(z.testzip() is None and len(z.namelist()) == 9 and
              set(z.namelist()) == set(hashes) | {"SHA256.json"}, "archive")
        for name, digest in hashes.items():
            check(sha(z.read(name)) == digest, name)
        check(hashes["input_tape.csv"] == TAPE_SHA, "tape")
        x, results, trace = [
            pd.read_csv(io.BytesIO(z.read(n + ".csv")))
            for n in ("input_tape", "adaptive_results", "daily_policy_trace")
        ]
    check(np.array_equal(x.UTC.to_numpy(),
                         pd.date_range("2025-02-01", periods=514).strftime("%Y-%m-%d")),
          "calendar")
    x = x.set_index("UTC")
    check(np.isfinite(x.to_numpy()).all(), "missing input")
    check(len(trace) == 333 * 16 and len(results) == 96, "scope")
    check(not trace.duplicated(["core", "basket", "policy", "UTC"]).any(), "trace key")
    check(not results.duplicated(["core", "basket", "policy", "window", "fee"]).any(),
          "grid key")
    return x, results, trace


def paid(a, w):
    """Charge additional changes of sleeve multipliers, entry and terminal included."""
    turn = np.abs(np.diff(w, axis=0, prepend=np.zeros_like(w[:1]))).sum(axis=1)
    turn[-1] += np.abs(w[-1]).sum()
    return (a * w).sum(axis=1) - CHARGE * turn, CHARGE * turn


def metrics(p):
    nav = np.r_[NAV, NAV + np.cumsum(p)]
    check(nav.min() > 0, "nonpositive NAV")
    r = p / nav[:-1]
    k = int(np.ceil(0.05 * len(r)))
    return dict(net=float(sum(p)), es05_loss_pct=float(-100 * np.sort(r)[:k].mean()),
                mdd_pct=float(100 * np.max(1 - nav / np.maximum.accumulate(nav))),
                vol_daily_pnl=float(np.std(p, ddof=1)))


def paired_blocks(n, length):
    """Resample one common index for the paired daily labels; policies kept fixed."""
    rng = np.random.default_rng(SEED)
    width = (n + length - 1) // length
    start = rng.integers(n, size=(DRAWS, width))
    return ((start[:, :, None] + np.arange(length)) % n).reshape(DRAWS, -1)[:, :n]


def interval(point, boot):
    return [float(point), *np.quantile(boot, [0.025, 0.975]).tolist()]


def lagged_beta(a, b):
    """Frozen-window projection for attribution, not a funded hedge."""
    beta = []
    for i in range(START, len(a), STEP):
        end = i - LAG + 1
        s = slice(end - WIN, end)
        var = np.var(b[s], ddof=1)
        check(var > 0 and len(a[s]) == WIN, "beta unidentified")
        beta.append(np.cov(a[s], b[s])[0, 1] / var)
    return np.repeat(beta, STEP)[:len(a) - START]


def role_stats(core, y, ix):
    """Rank simulated core dollars inside each draw, not once before resampling."""
    k = int(np.ceil(len(core) * 0.05))
    worst = np.argsort(core, kind="stable")[:k]
    events = y[worst]
    sampled = np.argpartition(core[ix], k - 1, axis=1)[:, :k]
    event_draws = y[np.take_along_axis(ix, sampled, axis=1)]
    return dict(
        k=k, tail_sum=float(events.sum()), average_daily=float(y.mean()),
        tail_minus_all_per_day=interval(events.mean() - y.mean(),
                                        event_draws.mean(1) - y[ix].mean(1)),
        tail_sum_ex_best_day=float(events.sum() - events.max()),
        n_occupied_fixed_14d_bins=int(len(set(worst // STEP))),
    )


def run(package):
    x, results, tr = load(package)
    sample = x.iloc[START:]
    n = len(sample)
    ix = paired_blocks(n, STEP)
    out = dict(
        uid="XVI_ROLE_DIAGNOSTIC_V1", archive_sha256=ZIP_SHA,
        input_sha256=TAPE_SHA, role="historical_secondary_exploration",
        first=sample.index[0], last=sample.index[-1], days=n,
        lifecycle_override=False, authority=0, prospective_days=0, T0=None,
        fixed_parameters=dict(window=WIN, lag=LAG, step=STEP, switch_per_l1=CHARGE, nav=NAV),
        bootstrap={"draws": DRAWS, "seed": SEED, "primary_block": STEP,
                   "type": "paired circular percentile; [point, q025, q975]; conditional on realized paths"},
        assumptions=[
            "Consumed labels, no raw-instrument, net-execution, FX, session, or collateral replay.",
            "Weights are multipliers of USD=USDT net tapes, not funded capital or comparable gross.",
            "ADD=core+overlay; SUB=.75 core+.25 overlay; IDLE=.75 core, rest zero yield.",
            "Costs embedded in tape plus 1000 x 10bp per L1 change incl. overlay entry/exit.",
            "Core coefficients fixed; no incremental core liquidation/reopening fee identifiable.",
            "Neutral=equal sleeves at identical daily sum of weights; its own switching proxy is recomputed.",
            "ES ranked separately on each portfolio return path; role events ranked on core cash PnL.",
            "Peers=(ETF_EW+PERP_RES_MOM)/2. AF01=Low Idio; AF02=Residual Momentum; AF07=ETF_EW.",
            "Projection beta: previous 90 labels through t-2, refreshed each 14 labels, no alpha subtraction.",
            "CIs are marginal diagnostics; no refit, selection correction, independent trials or acceptance tests.",
        ],
        by_core={},
    )
    tilt = results[results.basket == "4WAY"].pivot(
        index=["core", "window", "fee"], columns="policy", values="es05_pct")
    harm = tilt.RETURN_TILT - tilt.STATIC
    out["grid"] = {
        "nonpositive_paths": int((results.net <= 0).sum()),
        "negative_three_way_dynamic_deltas": int(((results.basket == "3WAY") &
             (results.policy != "STATIC") & (results.delta_vs_static < 0)).sum()),
        "four_way_return_tilt_es_worse": int((harm > 0).sum()),
        "four_way_return_tilt_es_change_pp_range": [float(harm.min()), float(harm.max())],
    }
    for core in ("EQ1", "EQ2"):
        b = sample[core].to_numpy()
        full = x[core].to_numpy()
        low = x.PERP_LOWIDIO.to_numpy()
        peer = (x.ETF_EW.to_numpy() + x.PERP_RES_MOM.to_numpy()) * 0.5
        beta = lagged_beta(low, full)
        low_net_beta = low[START:] - beta * b
        # Changing future prices must not change pre-decision coefficients.
        for k in range(START, len(x), STEP):
            u, v = low.copy(), full.copy()
            u[k - LAG + 1:] *= -2
            v[k - LAG + 1:] *= 3
            near(lagged_beta(u, v)[:k - START + 1], beta[:k - START + 1])
        portfolios = {"CORE": metrics(b), "IDLE": metrics(0.75 * b)}
        roles = {
            "AF01": low[START:], "AF01_minus_peers": (low - peer)[START:],
            "AF01_minus_lagged_beta_core": low_net_beta,
            "AF02": sample.PERP_RES_MOM.to_numpy(),
            "AF07": sample.ETF_EW.to_numpy(),
            "GOLD_RESET_minus_HOLD": (sample.GOLD_RESET - sample.GOLD_HOLD).to_numpy(),
            "ALWAYS": sample.ALWAYS.to_numpy(),
        }
        bundle = dict(portfolios=portfolios, avg_lagged_beta=float(beta.mean()),
                      by_basket={}, roles={k: role_stats(b, y, ix) for k, y in roles.items()})
        out["by_core"][core] = bundle
        for basket, names in BASKETS.items():
            a = sample[names].to_numpy()
            equal = np.full_like(a, 1 / len(names))
            fixed, basecost = paid(a, equal)
            sub = 0.75 * b + 0.25 * fixed
            diffs = {"sub_minus_idle": 0.25 * fixed, "sub_minus_core": sub - b}
            portfolios[basket + "_ADD_STATIC"] = metrics(b + fixed)
            portfolios[basket + "_SUB_STATIC"] = metrics(sub)
            by_policy = {}
            for policy in POLICIES:
                rows = tr[(tr.core == core) & (tr.basket == basket) & (tr.policy == policy)]
                check(np.array_equal(rows.UTC, sample.index), "trace dates")
                w = rows[names].to_numpy()
                check(np.isfinite(w).all() and w.min() >= 0 and
                      w.sum(axis=1).max() <= 1 + 1e-12, "weight constraints")
                obs, cost = paid(a, w)
                near(obs + b, rows.pnl)
                near(cost, rows.cost)
                if policy == "STATIC":
                    near(w, equal)
                    continue
                neutral, _ = paid(a, w.sum(axis=1, keepdims=True) * equal)
                if policy != "GATE":
                    near(neutral, fixed)
                    neutral = fixed
                delta = obs - fixed
                selection = obs - neutral
                budget = neutral - fixed
                near(delta, selection + budget)
                attr = ((w - equal) * a).sum(0)
                near(attr.sum() - (cost - basecost).sum(), delta.sum())
                by_policy[policy] = dict(
                    additive_vs_static=interval(delta.sum(), delta[ix].sum(1)),
                    selection_vs_neutral=interval(selection.sum(), selection[ix].sum(1)),
                    budget_only_vs_static=interval(budget.sum(), budget[ix].sum(1)),
                    sleeve_effect_pre_switch=dict(zip(names, attr.tolist())),
                    extra_switching=float((cost - basecost).sum()),
                    sub_vs_static=float(0.25 * delta.sum()),
                    sub_metrics=metrics(0.75 * b + 0.25 * obs),
                )
            bundle["by_basket"][basket] = {
                "static_paired": {k: interval(v.sum(), v[ix].sum(1)) for k, v in diffs.items()},
                "dynamic": by_policy,
            }
        if core == "EQ2":
            sens = {}
            for length in (7, 28):
                idx = paired_blocks(n, length)
                sens[length] = {k: role_stats(b, y, idx)["tail_minus_all_per_day"]
                                for k, y in roles.items() if k.startswith("AF01")}
                # Reuse the published paired return-tilt path; no recalibration.
                pick = tr[(tr.core == core) & (tr.basket == "4WAY")]
                change = (pick[pick.policy == "RETURN_TILT"].pnl.to_numpy()
                          - pick[pick.policy == "STATIC"].pnl.to_numpy())
                sens[length]["return_tilt_4way_delta"] = interval(change.sum(), change[idx].sum(1))
            bundle["sensitivity"] = sens
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zipfile", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = run(args.zipfile)
    encoded = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "evaluation.json"
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(encoded + "\n")
    print(path.name, sha(path.read_bytes()), result["grid"])


if __name__ == "__main__":
    main()
