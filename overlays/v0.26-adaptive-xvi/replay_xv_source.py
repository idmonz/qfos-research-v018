"""QFOS XV spot-only historical source reconciliation; no API or order calls.

python -B replay_xv_source.py QFOS_XV_MultiAsset_Alpha_Qualification.zip rows.json
rows.json is an object {SYMBOL: [[open_ms, "open", ...], ...], ...}. Save the
original 12-field arrays for each symbol, including decimal strings and padding.
A new data vintage must be held separately; do not overwrite the source locks.
"""
import argparse
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile
import zipimport

import numpy as np
import pandas as pd


PIN = "ddff623614efa427c15a85ce96b1d552161d0da21324f558a0bb0053f6325196"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "PAXGUSDT")
PARAMS = dict(interval="1d", limit=607, startTime=1730419200000, endTime=1782863999999)
# Receipt for observed public calls, not the timestamp of subsequent local replays.
LOCK = {
  "BTCUSDT": {
    "requested_utc": "2026-12-15T13:26:40.359Z",
    "received_utc": "2026-12-15T13:26:40.996Z",
    "canonical_bytes": 114059,
    "sha256": "3cb0692fc31d9cd6163495f5017bfb29c10079487d61b694b94491a0b91689d5",
    "repeat_identical": True
  },
  "ETHUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:40.742Z",
    "canonical_bytes": 112170,
    "sha256": "33bbb548f609560471c862937fc035fa2a3a9783d973082e0d383b41b16706d4",
    "repeat_identical": True
  },
  "SOLUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:41.311Z",
    "canonical_bytes": 109705,
    "sha256": "566a57c1d93001e4002227114f700acc76765236db097b4a61b90317373d6f50",
    "repeat_identical": True
  },
  "BNBUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:40.652Z",
    "canonical_bytes": 108165,
    "sha256": "ae967bd10cde1fa0e419ae7d705b9d59831016f361e70a12af437af25940391d",
    "repeat_identical": True
  },
  "XRPUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:40.679Z",
    "canonical_bytes": 107050,
    "sha256": "e3016d4cb7c02d9b70a12c76b1b65f5950d939905b66f7ecaf1c50d13c257410",
    "repeat_identical": True
  },
  "ADAUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:40.691Z",
    "canonical_bytes": 105896,
    "sha256": "ad84538d87fb9ea419e816449ee4eb4fe5cb243d913f5aadc15742ae29480a04",
    "repeat_identical": True
  },
  "PAXGUSDT": {
    "requested_utc": "2026-12-15T13:26:40.360Z",
    "received_utc": "2026-12-15T13:26:40.745Z",
    "canonical_bytes": 106233,
    "sha256": "8f7dc0bc4fe2584dc86f898d477eb178c741b4170fb5a75ccda7f29636862298",
    "repeat_identical": True
  }
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def frame(sym, rows):
    payload = json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()
    info = LOCK[sym]
    require(sha(payload) == info["sha256"] and len(payload) == info["canonical_bytes"],
            "source vintage mismatch: " + sym)
    require(len(rows) == 607, "bars")
    for i, row in enumerate(rows):
        t = PARAMS["startTime"] + i * 86_400_000
        require(len(row) == 12 and row[0] == t and row[6] == t + 86_399_999, sym)
    a = np.array([[float(row[k]) for k in (1, 4, 7)] for row in rows])
    return pd.DataFrame(dict(UTC=pd.date_range("2024-11-01", "2026-06-30"),
                             open=a[:, 0], close=a[:, 1], quote_volume=a[:, 2]))


def risk(p):
    nav = np.r_[10000, 10000 + p.cumsum()]
    r = p / nav[:-1]
    return dict(net=float(p.sum()), mdd_pct=float(100 * max(1 - nav / np.maximum.accumulate(nav))),
                es05_loss_pct=float(-100 * np.sort(r)[:26].mean()))


def compare(engine, frames, plain, tape):
    # Identical dated gross targets; deliberately discard which of six names was hit.
    old = engine.scores_crypto

    def matched(name, *args):
        w = old(name, *args)
        return np.full_like(w, w.mean())

    engine.scores_crypto = matched
    rows = {}
    try:
        for rate, rec in zip((0.001, 0.003), plain):
            control = engine.replay(frames, "SHOCK_PLAIN", "2025-02-01", "2026-06-30", rate, "crypto")
            require(rec.active.equals(control.active), "placebo date mismatch")
            p = rec.pnl.to_numpy()
            q = control.pnl.to_numpy()
            d = p - q
            rng = np.random.default_rng(1614)
            ix = (rng.integers(514, size=(9999, 37, 1)) + np.arange(14)) % 514
            paired = d[ix.reshape(9999, -1)[:, :514]].sum(axis=1)
            joined = {}
            for c in ("EQ1", "EQ2"):
                b = tape[c].to_numpy()
                joined[c] = dict(core=risk(b), plus_shock=risk(b + p), plus_placebo=risk(b + q))
            rows[str(rate)] = dict(plain_net=float(p.sum()), placebo_net=float(q.sum()),
                                   placebo_fee=float(control.fee.sum()), paired_net=float(d.sum()),
                                   paired95=np.quantile(paired, [.025, .975]).tolist(), additive=joined)
    finally:
        engine.scores_crypto = old
    return dict(results=rows,
                design="Post-hoc, same dates and target gross, equal across six names; independent fees.",
                ci="14d circular paired blocks, seed 1614, 9999 draws, conditional on realized paths.",
                limits="Fixed core net tape plus sleeve; rates vary on sleeve only, no shared order book.")


def reconcile(path, frames):
    require(sha(path.read_bytes()) == PIN, "XV package changed")
    with zipfile.ZipFile(path) as z:
        hashes = json.loads(z.read("SHA256.json"))
        require(z.testzip() is None and len(hashes) == 38, "XV CRC or scope")
        for key, digest in hashes.items():
            require(sha(z.read(key)) == digest, key)
        gold = pd.read_csv(io.BytesIO(z.read("prior_frontier/paxg_open_close.csv")),
                           parse_dates=["UTC"])
        observed = pd.read_csv(io.BytesIO(z.read("observed.csv")))
        tape = pd.read_csv(io.BytesIO(z.read("combined_tape.csv")), index_col="UTC")
    pd.testing.assert_frame_equal(gold, frames["PAXGUSDT"][list(gold)], check_exact=True)
    # Reuse only the audited, exact offline module. No extraction or repo edits.
    spec = importlib.util.spec_from_loader("replay_xv", zipimport.zipimporter(str(path)))
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)
    require(tuple(engine.CRYPTO) == SYMBOLS[:-1], "changed universe")
    exp = observed[(observed.market == "Crypto") & (observed.period == "Q26")].set_index("policy")
    require(len(exp) == 8, "scope")
    summary, active, plain = {}, {}, None
    for name, row in exp.iterrows():
        a, b = [engine.replay(frames, name, "2025-02-01", "2026-06-30", fee, "crypto")
                for fee in (0.001, 0.003)]
        require(len(a) == 514 and list(a.index.strftime("%Y-%m-%d")) == list(tape.index),
                "calendar")
        require(a.index.equals(b.index) and a.active.equals(b.active), "cost path")
        active[name] = a.active
        if name == 'SHOCK_PLAIN':
            plain = (a, b)
        net, stressed, cost = map(float, (a.pnl.sum(), b.pnl.sum(), a.fee.sum()))
        error = [net - row.net, stressed - row.stress_net, cost - row.cost]
        require(max(map(abs, error)) <= 0.0000051 and int(a.active.sum()) == row.active, name)
        require(abs(net - stressed - 2 * cost) < 1e-7, "fee identity")
        require(abs(net - a.nav.iloc[-1] + 10000) < 1e-7, "NAV identity")
        rec = dict(net=net, stress_net=stressed, fee=cost, gross_before_fee=net + cost,
                   active_days=int(a.active.sum()), errors_vs_XV_net_stress_fee=error,
                   pnl_sha256=sha(a[["pnl"]].to_csv(lineterminator="\n").encode()))
        if name in ("SHOCK_PLAIN", "SHOCK_REBOUND"):
            rec.update(
                nonzero_pnl_days=int((a.pnl.abs() > 1e-8).sum()),
                consecutive_active_runs=int((a.active & ~a.active.shift(1, fill_value=False)).sum()),
                net_on_inactive_labels=float(a.pnl[~a.active].sum()),
                net_2025_Feb_to_Dec=float(a.pnl[a.index.year == 2025].sum()),
                net_2026_Jan_to_Jun29=float(a.pnl[a.index.year == 2026].sum()),
                core_worst26_pnl={
                    c: float(a.pnl.iloc[np.argsort(tape[c].to_numpy())[:26]].sum())
                    for c in ("EQ1", "EQ2")
                },
            )
        summary[name] = rec
    return dict(
        uid="XV_Q26_SPOT_RECONCILIATION_1", authority=0, prospective_days=0, T0=None,
        source="Binance public Spot klines via read-only connector, UTC", params=PARAMS,
        ordered_symbols=SYMBOLS, locks=LOCK, source_sha256_encoding=(
            "Per-symbol UTF-8 compact JSON array, unmodified decimal strings; not HTTP bytes. "
            "Times refer to the matching second retrieval, not point-in-time market availability."),
        xv_zip_sha256=PIN, replay_sha256=hashes["replay_xv.py"],
        pnl_encoding="pandas 2.2.3, UTC index + pnl, CSV LF, UTF-8",
        window="2025-02-01 through 2026-06-29 UTC labels; exit 2026-06-30 open",
        reference_nav=10000, reference_target=1000, fee_rates=[0.001, 0.003],
        fresh_public_paxg_matches_XIV_dates_opens_closes=607,
        matched_published_net_totals=16, matched_active_days_by_policy=8,
        shock_active_overlap_days=int((active["SHOCK_PLAIN"] & active["SHOCK_REBOUND"]).sum()),
        spot=summary, matched_comparator=compare(engine, frames, plain, tape),
        limits=[
            "New historical source replay, not recovery of the original failed SHOCK transfer.",
            "Reconstruction from public spot bars, not fill, funding, ETF, or wallet evidence.",
            "Activity is post-rebalance exposure, not independent events; inactive dates can incur fees.",
            "Core worst days selected ex post only. No new policy, promotion or trading permission.",
        ],
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("xv", type=Path)
    ap.add_argument("rows", type=Path)
    args = ap.parse_args()
    data = json.loads(args.rows.read_text(encoding="utf-8"))
    require(set(data) == set(SYMBOLS), "wrong symbols")
    result = reconcile(args.xv, {s: frame(s, data[s]) for s in SYMBOLS})
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
