"""QFOS XVI research sidecar. Python 3.10+. No order, broker or promotion interface.

Usage: python -B health.py input_tape.csv fresh_output_dir --registry Q26_REGISTRY.csv
Outputs are immutable diagnostics on a consumed tape. No live state is inferred.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import random
import statistics as st
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

TAPE = "82977732e6da32f4943d52aaf081d71842ed0038dbe538bebfe56e9109932f47"
REG = "87f27b0c59b56195f4f06b28eebe0f83859d58d14415dbdee11fd706b3465f39"
COLS = "EQ1 EQ2 ALWAYS PERP_RES_MOM PERP_LOWIDIO GOLD_HOLD GOLD_TREND GOLD_CRISIS GOLD_RESET ETF_EW SPY_HOLD".split()
STATES = ("HEALTHY", "WATCH", "DECAYING", "DORMANT", "RECOVERY_WATCH",
          "INVALID_IMPLEMENTATION", "DATA_BLOCKED")
REOPEN = {
    "cost": "observed_fee_and_fill_frontier",
    "mechanism": "new_payer_or_structure",
    "implementation": "independent_fixed_version_replay",
    "data": "recovered_asof_and_coverage",
    "crowding": "new_participant_concentration",
    "regime": "observable_market_change",
    "power": "fresh_eligible_episodes",
    "role": "new_matched_portfolio_contract",
    "capital": "verified_wallet_and_margin_ladders",
    "reference": "frozen_comparable_baseline",
}
# Local study IDs denote research tracks, not new entries in the global trial ledger.
TRACKS = (
    ("EQ1", "core", "EQ1", "reference"), ("EQ2", "core", "EQ2", "reference"),
    ("AF01", "diversifier", "PERP_LOWIDIO", "role"),
    ("AF02", "relative_value", "PERP_RES_MOM", "regime"),
    ("AF03", "liquidity_reversal", None, "mechanism"),
    ("AF04", "gold_timing", "GOLD_TREND", "regime"),
    ("AF05", "crisis_hedge", "GOLD_CRISIS", "role"),
    ("AF06", "dual_asset_rotation", None, "mechanism"),
    ("AF07", "macro_beta", "ETF_EW", "role"),
    ("AF08", "multiasset_trend", None, "mechanism"),
    ("AF09", "relative_strength", None, "mechanism"),
    ("AF10", "defensive", None, "regime"),
    ("AF11", "shock_rebound", None, "power"),
    ("AF12", "daily_lead_lag", None, "mechanism"),
    ("AF13", "weekend_liquidity", None, "cost"),
    ("AF14", "low_beta", None, "regime"),
    ("GOLD_RESET", "control", "GOLD_RESET", "reference"),
    ("GOLD_HOLD", "control", "GOLD_HOLD", "reference"),
    ("SPY_HOLD", "control", "SPY_HOLD", "reference"),
    ("L", "diversifier", None, "role"), ("SHOCK_PLAIN", "event", None, "power"),
    ("PINE_NATIVE", "signal_parity", None, "data"),
    ("EQUITY_GAP", "same_open_signal_fill", None, "implementation"),
    ("Q26_ABSORB", "incomplete_exits", None, "data"),
)
# These are prospective prerequisites, NOT assertions about historical failure.
Q26_GATES = {"Q26_ALWAYS": "capital", "Q26_GATE": "cost", "Q26_VENUE": "capital",
             "Q26_INVERSE": "capital", "Q26_MEMORY": "mechanism",
             "Q26_MEMFLOW": "mechanism", "Q25_GRID": "cost", "Q25_VOL": "role"}


def require(x, message):
    if not x:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def wire(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


@dataclass(frozen=True)
class Window:
    """Externally adjudicated, terminal *research* evidence; never a policy command.

    Days are disjoint UTC ordinals. effect_lo/hi are adjusted bounds on the frozen
    role-specific contrast net of costs, with positive = better than control.
    A reference is an externally verified evidence index, not proof by itself.
    """
    uid: str
    cohort: str
    start: int
    stop: int
    cause: str
    min_episodes: int
    threshold: float
    count: int | None = None
    effect_lo: float | None = None
    effect_hi: float | None = None
    gross: float | None = None
    cost: float | None = None
    net: float | None = None
    risk_pass: bool | None = None
    capital_pass: bool | None = None
    mechanism_intact: bool | None = None
    implementation_ok: bool | None = None
    data_ok: bool | None = None
    blind_released: bool = False
    prospective: bool = False
    evidence_hash: str | None = None
    reason_proof: str | None = None
    proof_hash: str | None = None


def valid_hash(value):
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value) and len(set(value)) > 1)


def label(w):
    require(w.uid and w.cohort and w.cause in REOPEN, "missing identity/cause")
    require(all(type(i) is int and i > 0 for i in (w.start, w.stop, w.min_episodes))
            and w.stop >= w.start and finite(w.threshold), "invalid contract")
    if w.implementation_ok is False:
        return "INVALID_IMPLEMENTATION"
    if (w.implementation_ok is not True or w.data_ok is not True
            or w.blind_released is not True or w.prospective is not True
            or not valid_hash(w.evidence_hash)):
        return "DATA_BLOCKED"
    if (not all(map(finite, (w.gross, w.cost, w.net, w.effect_lo, w.effect_hi)))
            or type(w.count) is not int or w.count < 0 or w.cost < 0
            or w.effect_hi < w.effect_lo or not math.isclose(w.gross-w.cost, w.net, rel_tol=1e-10, abs_tol=1e-8)
            or any(type(b) is not bool for b in (w.risk_pass, w.capital_pass, w.mechanism_intact))):
        return "DATA_BLOCKED"
    if w.count < w.min_episodes:
        return "INSUFFICIENT"
    if w.effect_hi < w.threshold and (not w.mechanism_intact or not w.risk_pass or not w.capital_pass):
        return "WEAK"
    if w.effect_lo > w.threshold and w.mechanism_intact and w.risk_pass and w.capital_pass:
        return "STRONG"
    return "INCONCLUSIVE"


def transition(previous, w, prior=None):
    """Pure hypothetical classification, not a trust/approval or collection boundary.

    Historic failure reason must be carried by the caller across observations.
    A qualifying contract must prespecify window size, error spending and floor.
    Corrected implementations require a distinct UID, not an in-place recovery.
    """
    require(previous in STATES, "unknown state")
    if previous == "INVALID_IMPLEMENTATION":
        return previous
    current = label(w)
    if current in ("DATA_BLOCKED", "INVALID_IMPLEMENTATION"):
        return current
    old = None
    if prior is not None:
        require((prior.uid, prior.cohort, prior.cause, prior.threshold, prior.min_episodes)
                == (w.uid, w.cohort, w.cause, w.threshold, w.min_episodes)
                and prior.stop < w.start and w.evidence_hash != prior.evidence_hash,
                "non-independent or changed contract")
        old = label(prior)
    proof = w.reason_proof == REOPEN[w.cause] and valid_hash(w.proof_hash)
    if previous in ("DORMANT", "DATA_BLOCKED", "RECOVERY_WATCH", "DECAYING"):
        if current == "STRONG" and proof:
            return ("HEALTHY" if previous == "RECOVERY_WATCH" and old == "STRONG"
                    and prior.reason_proof == w.reason_proof and valid_hash(prior.proof_hash)
                    else "RECOVERY_WATCH")
        if previous in ("DORMANT", "RECOVERY_WATCH", "DATA_BLOCKED"):
            return "DORMANT"
        return "DORMANT" if old == current == "WEAK" else "DECAYING"
    if current == "WEAK":
        return "DECAYING"
    if current == old == "STRONG" and proof and prior.reason_proof == w.reason_proof and valid_hash(prior.proof_hash):
        return "HEALTHY"
    return "WATCH"


def read_inputs(tape, registry):
    raw = Path(tape).read_bytes()
    require(digest(raw) == TAPE, "XVI input changed; new provenance required")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    dates = [r["UTC"] for r in rows]
    require(list(rows[0]) == ["UTC"] + COLS and len(rows) == 514
            and dates == [str(date(2025, 2, 1)+timedelta(days=i)) for i in range(514)], "bad grid")
    series = {k: [float(r[k]) for r in rows] for k in COLS}
    require(all(all(map(finite, a)) for a in series.values()), "unknown P&L")
    reg = Path(registry).read_bytes()
    require(digest(reg) == REG, "Q26 registry changed; new provenance required")
    base = list(csv.DictReader(io.StringIO(reg.decode("utf-8-sig"))))
    require(len(base) == len({r["model"] for r in base}) == 17
            and all(r["authority"] == "0" for r in base), "baseline drift")
    return dates, series, base

def es(a):
    # Fixed daily-dollar loss. Re-rank each portfolio, not the sleeve on old tail dates.
    return -st.fmean(sorted(a)[:math.ceil(len(a)*.05)])


def beta(a, b):
    v = st.variance(b)
    return st.covariance(a, b)/v if v else None


def summary(a, core):
    worst = sorted(range(len(a)), key=core.__getitem__)[:math.ceil(len(a)*.05)]
    peak = pnl = drawdown = 0.0
    for v in a:
        pnl += v
        peak = max(peak, pnl)
        drawdown = max(drawdown, peak-pnl)
    return dict(net=sum(a), sd=st.stdev(a), dd_usdt=drawdown, es05_usdt=es(a),
                corr_EQ2=st.correlation(a, core) if st.variance(a) and st.variance(core) else None,
                beta_EQ2_pnl=beta(a, core), EQ2_tail_n=len(worst),
                EQ2_tail_sum=sum(a[i] for i in worst))


def snapshot(model, version, role, column, gate, x):
    h = None
    if column:
        a, core = x[column], x["EQ2"]
        h = summary(a, core)
        h.update(window_2025=sum(a[:334]), window_2026_H1_to_Jun29=sum(a[334:]),
                 last90=summary(a[-90:], core[-90:]))
        if column in ("GOLD_TREND", "GOLD_CRISIS", "ETF_EW"):
            refs = ["SPY_HOLD"] if column == "ETF_EW" else ["GOLD_RESET", "GOLD_HOLD"]
            h["net_vs_named_controls"] = {k: sum(a)-sum(x[k]) for k in refs}
    return dict(uid=f"{model}@{version}:{role}", model=model, version=version,
                role=role, source_column=column, historical=h,
                current="INVALID_IMPLEMENTATION" if model == "EQUITY_GAP" else "DATA_BLOCKED",
                reason="same_open_signal_fill" if model == "EQUITY_GAP" else "no_qualified_fresh_cohort",
                reopen=REOPEN[gate], qualification="SOURCE_UNCHANGED", authority=0)


def registry(base, series):
    original = [snapshot(r["model"], r["period"], r["role"],
                         "ALWAYS" if r["model"] == "Q26_ALWAYS" else None,
                         Q26_GATES.get(r["model"], "data"), series)
                | {"source_row": r} for r in base]
    added = [snapshot(k, "XVI-study", role, col, gate, series) for k, role, col, gate in TRACKS]
    return dict(schema="health-sidecar-v1", states=STATES, parent_sha256=REG,
                tape_sha256=TAPE, local_version_is_not_strategy_source_uid=True,
                label_range=["2025-02-01", "2026-06-29"], authority=0, prospective_days=0,
                missing_not_zero=["turnover", "gross", "cost", "cost_to_gross", "margin", "capacity",
                                  "market_beta", "effective_events", "forecast", "fx", "asof_receipts"],
                rows=original+added)


def history(x, dates, reg):
    # Sparse diagnostic change log, not an economic trial ledger or a backdated state.
    keys = {r["source_column"]: r["uid"] for r in reg["rows"] if r["source_column"]}
    last = {}
    head = TAPE
    for t in range(181, len(dates), 14):
        for k, a in x.items():
            last90 = a[t-91:t-1]  # cutoff is t-2 inclusive
            pnl = sum(last90)
            flag = "POS" if pnl > 0 else "NEG" if pnl < 0 else "FLAT"
            if k in last and flag == last[k]:
                continue
            line = dict(uid=keys[k], label=dates[t], through=dates[t-2], n=90,
                        prior=last.get(k), sign=flag, net90=round(pnl, 10),
                        scope="OVERLAPPING_HISTORICAL_DIAGNOSTIC", authority=0, prev=head)
            head = digest(wire(line))
            yield line | {"hash": head}
            last[k] = flag


def split_paths(x, name):
    """AF01 attribution, identical ETF and residual legs, cash earns zero.

    If a lower EQ exposure replicates tail protection there is no need to
    attribute it all to a new diversifier. Clipped beta replication cannot
    guarantee simultaneous volatility, gross, cash or collateral equality.
    """
    b, l = x[name], x["PERP_LOWIDIO"]
    paths, weights = [], []
    for t in range(181, len(b)):
        if (t-181) % 14 == 0:
            coeff = beta(l[t-91:t-1], b[t-91:t-1])
            require(coeff is not None, "zero-variance control")
            w = min(1., max(0., 1+coeff/3))
        shared = (x["ETF_EW"][t]+x["PERP_RES_MOM"][t])/3
        paths.append((b[t]+shared+l[t]/3, b[t]+shared, w*b[t]+shared))
        weights.append(w)
    return list(zip(*paths)), weights


def counterfactual(x, name, reps=1999):
    seq, weights = split_paths(x, name)
    actual, cash, reduced = seq
    n = len(actual)
    result = dict(n=n, mean_control_weight=st.fmean(weights),
                  paths={k: {"net": sum(a), "es05": es(a), "sd": st.stdev(a)}
                         for k, a in zip(("AF01", "CASH", "CORE_REDUCED"), seq)},
                  es_improvement_vs_cash=es(cash)-es(actual),
                  es_improvement_vs_reduced=es(reduced)-es(actual))
    # Reuse paired index paths. Conditional on the historical fitted weights;
    # not a test of model selection or recursive refitting in fresh samples.
    rng = random.Random(35014)
    deltas = []
    for _ in range(reps):
        ix = []
        for _ in range(math.ceil(n/14)):
            start = rng.randrange(n)
            ix.extend((start+i) % n for i in range(14))
        af, ca, red = (es([a[i] for i in ix[:n]]) for a in seq)
        deltas.append((ca-af, red-af))
    for j, k in enumerate(("cash", "reduced")):
        order = sorted(d[j] for d in deltas)
        result["paired95_"+k] = [order[int(p*(reps-1))] for p in (.025, .975)]
    return result


def build(tape, source):
    dates, x, parent = read_inputs(tape, source)
    reg = registry(parent, x)
    events = list(history(x, dates, reg))
    doc = wire(reg)+b"\n"
    log = b"".join(wire(e)+b"\n" for e in events)
    result = dict(tape_sha256=TAPE, source_registry_sha256=REG,
                  registry_sha256=digest(doc), history_sha256=digest(log),
                  n_models=len(reg["rows"]), n_changes_including_initial=len(events),
                  history_tail=events[-1]["hash"], authority=0, prospective_days=0,
                  scope="EXPLORATORY_CONSUMED_TAPE_ONLY",
                  diagnostics="14d step, t-2 90d rolling sign; not independent trials or states",
                  comparison="2025-08-01..2026-06-29 daily USD=USDT labels; full 3WAY AF01/3 vs idle third and clipped [0,1] core multiplier 1+beta(AF01,core)/3. No new transition fees, fills, FX or collateral replay.",
                  resampling="Worst ceil(.05*n) dollars reranked per path; 14-day circular paired blocks, seed 35014, 1999 draws, lower-index percentile 95%, frozen realized weights, no multiplicity adjustment.",
                  paired={k: counterfactual(x, k) for k in ("EQ1", "EQ2")})
    return {"health_registry.json": doc, "decay_recovery.jsonl": log,
            "health_receipt.json": wire(result)+b"\n"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tape", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--registry", default=Path(__file__).parent.parent/"v0.26"/"REGISTRY.csv", type=Path)
    a = p.parse_args()
    artifacts = build(a.tape, a.registry)
    a.output.mkdir(exist_ok=True, parents=True)
    for k, data in artifacts.items():
        path = a.output/k
        require(not path.is_symlink() and (not path.exists() or path.read_bytes() == data),
                "refusing changed output: "+k)
    for k, data in artifacts.items():
        if not (a.output/k).exists():
            with (a.output/k).open("xb") as f:
                f.write(data)
    print(artifacts["health_receipt.json"].decode().strip())


if __name__ == "__main__":
    main()
