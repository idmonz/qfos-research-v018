"""Bind health annotations to verified, immutable QFOS8 output; never allocate."""
import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path


def json_sha(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                            allow_nan=False).encode()).hexdigest()


def utc(value):
    when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if when.utcoffset() is None or when.utcoffset().total_seconds() != 0:
        raise ValueError("UTC required")
    return when


def bind_measurements(result, verify, annotations, *, as_of):
    """Exact fund alpha IDs only. A research annotation never changes a fund row."""
    verify(result)
    cutoff = utc(as_of)
    loaded = {}
    for alpha, row in annotations.items():
        if alpha not in result.alpha_ids:
            raise ValueError("no immutable Fund alpha binding")
        if set(row) != {"health_record_sha256", "available_at_utc"}:
            raise ValueError("unexpected annotation fields")
        h = row["health_record_sha256"]
        if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
            raise ValueError("invalid annotation hash")
        if utc(row["available_at_utc"]) > cutoff:
            raise ValueError("annotation not known at cutoff")
        loaded[alpha] = dict(row)
    if result.ledger_records and utc(result.ledger_records[-1].outcome_available_at_utc) > cutoff:
        raise ValueError("fund result not known at cutoff")
    out = {
        "schema": "qfos-adaptive-fund-readonly/v1", "as_of_utc": as_of,
        "fund_status": result.status, "evidence_scope": result.evidence_scope,
        "fund_result_sha256": result.result_sha256,
        "fund_ledger_head_sha256": result.ledger_head_sha256,
        "fund_row_count": result.row_count, "annotations": loaded,
        "authority": 0, "orders": 0, "positions_changed": False,
    }
    return out | {"sidecar_sha256": json_sha(out)}


def audit_fixture(foundation_root):
    """Use the pinned upstream runner, including authoritative verification."""
    import sys
    root = Path(foundation_root).resolve()
    engine = (root / "src/portfolio/shadow_fund_v1.py").read_bytes()
    import hashlib
    blob = hashlib.sha1(b"blob " + str(len(engine)).encode() + b"\0" + engine).hexdigest()
    if blob != "57e31840fb11cbaba6529b9e69db3893dc83dafe":
        raise ValueError("upstream QFOS8 engine blob does not match frozen pin")
    sys.path.insert(0, str(root))
    from scripts.verify_qfos8_shadow_fund import verify, synthetic_shadow_input, DEFAULT_POLICY
    from src.portfolio.shadow_fund_v1 import (evaluate_shadow_fund, load_shadow_fund_policy,
                                             verify_shadow_fund_result)
    native = verify()
    policy = load_shadow_fund_policy(DEFAULT_POLICY)
    empty = evaluate_shadow_fund(policy, None)
    sample = evaluate_shadow_fund(policy, synthetic_shadow_input())
    cutoff = "2026-01-01T00:00:00Z"
    records = {sample.alpha_ids[0]: {
        "health_record_sha256": json_sha({"fixture_only": True}),
        "available_at_utc": "2025-12-31T00:00:00Z",
    }}
    a = bind_measurements(empty, verify_shadow_fund_result, {}, as_of=cutoff)
    b = bind_measurements(sample, verify_shadow_fund_result, records, as_of=cutoff)
    rejects = 0
    for bad, when in [
        ({"alias": next(iter(records.values()))}, cutoff),
        (records, "2025-01-01T00:00:00Z"),
        ({sample.alpha_ids[0]: dict(next(iter(records.values())), target_weight=0.2)}, cutoff),
    ]:
        try:
            bind_measurements(sample, verify_shadow_fund_result, bad, as_of=when)
        except ValueError:
            rejects += 1
    if rejects != 3 or native["synthetic_row_count"] != 720 or b["authority"] != 0:
        raise RuntimeError("fund fixture invariant failed")
    verify_shadow_fund_result(sample)
    return {"upstream_verified": native["passed"], "synthetic_only": b,
            "blocked_real_path": a, "invalid_bindings_rejected": rejects}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("foundation_root", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit_fixture(args.foundation_root), indent=2, sort_keys=True))
