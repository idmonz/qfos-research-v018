"""Prospective planning only. No live data and no effect-dependent stopping."""

import hashlib
import json
import math
from pathlib import Path
from statistics import NormalDist

D = Path(__file__).resolve().parent


def plan():
    path = D.parent / "v0.23/Q23_STATS.json"
    data = path.read_bytes()
    h = hashlib.sha256(data).hexdigest()
    if h != "a00491039485af87d777f092882f67905d2ac6ac03e19ec8107b3df5b50eda76":
        raise ValueError("baseline drift")
    z = NormalDist()
    threshold = z.inv_cdf(1 - 0.05 / 16) + z.inv_cdf(0.8)
    arms = {}
    for n, r in json.loads(data).items():
        if not n.endswith("L"):
            continue
        se = max(k["se_pp"] for k in r["block"].values())
        arms[n] = {
            "control": r["base"],
            "max_se_annual_pp": se,
            "days_for_1pp_approx": math.ceil(1065 * (se * threshold) ** 2),
            "approx_MDE_365days_pp": se * threshold * math.sqrt(1065 / 365),
        }
    return {
        "status": "DRAFT_NOT_STARTED",
        "parent_stats": h,
        "alpha": 0.05,
        "holm_slots": 8,
        "reserved_p_one": ["A", "EQ1_ADD_A", "EQ2_ADD_A"],
        "power": 0.8,
        "effect_annual_pp": 1,
        "calendar_blocks": [7, 14, 28],
        "draws": 19999,
        "seed_rule": "250000+block",
        "arms": arms,
        "approximation": "Worst Q23 block SE, inverse square root time, Bonferroni planning only. Stationarity unverified. No feasibility or future effect implied.",
        "paired_clock": "UTC daily from first full day after signed T0 and warmup. As received only. Missing required inputs freeze the endpoint. No imputation, no interim efficacy looks. A single family evaluation requires all admitted arms at a jointly locked horizon.",
        "required_fields": [
            "venue",
            "symbol",
            "contract_id",
            "event_ms",
            "receive_ms",
            "available_ms",
            "decision_ms",
            "arrival_ms",
            "fill_ms",
            "settle_ms",
            "sequence",
            "rule_digest",
            "fee_schedule_digest",
            "funding_receipt_digest",
            "source_sha256",
            "revision",
            "eligible",
            "gap_reason",
        ],
        "observations": 0,
        "authority": 0,
    }


if __name__ == "__main__":
    b = (json.dumps(plan(), sort_keys=True, indent=2) + "\n").encode()
    p = D / "FUTURE_OBSERVATION_CONTRACT.json"
    if p.exists() and p.read_bytes() != b:
        raise ValueError("contract drift")
    if not p.exists():
        p.write_bytes(b)
    print({k: v["days_for_1pp_approx"] for k, v in plan()["arms"].items()})
