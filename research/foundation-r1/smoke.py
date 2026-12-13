import json
import jsonschema
import os
import uuid
from pathlib import Path
from bridge import (
    AUTH,
    E,
    Q,
    R,
    branches,
    canon,
    check,
    connect,
    digest,
    doc,
    inverse,
    load,
    maps,
    now,
    observation,
    q21,
    sha,
    src,
)
import tempfile
import build_index as evidence


def publish_local(path, b):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(temp, path)
            return "CREATED"
        except FileExistsError:
            check(
                not path.is_symlink() and path.read_bytes() == b, "conflicting receipt"
            )
            return "DUPLICATE_VERIFIED"
    finally:
        temp.unlink()


def run():
    schema = load(E / "schemas/run_record.schema.json")
    contract = load(E / "policy/archive_contract.json")
    for n in [
        "tools/build_index.py",
        "schemas/run_record.schema.json",
        "policy/archive_contract.json",
    ]:
        check(
            (E / n).read_bytes() == src("evidence", branches("evidence")["main"], n),
            "evidence source",
        )
    x = observation()
    result = connect(x)
    code = {p: sha(R / p) for p in ["base.py", "bridge.py", "smoke.py"]}
    body = dict(
        q21=q21,
        q21_receipts={
            n: sha(Q / "receipts" / n)
            for n in ["repair.json", "availability.json", "raw_seal.json"]
        },
        q21_parent_status=load(Q / "ACCEPTANCE.json")["status"],
        evidence_parent=branches("evidence")["main"],
        trace={
            key: x[key]
            for key in [
                "depth_clock",
                "received",
                "available",
                "bar_end",
                "bar_available",
                "qa",
                "strict",
                "symbol",
                "price",
                "volume_unit",
                "quote_volume_unit",
                "ofi",
                "mlofi",
                "resilience",
                "flow",
            ]
        },
        code=code,
        candidates={k: v["commit"] for k, v in maps.items()},
        batch=x["batch"],
        local_replay=True,
        day=x["day"],
        decision=x["decision"],
        grid=x["grid_hash"],
        raw=x["raw_hash"],
        weights=x["weights_hash"],
        ledger=x["ledger_hash"],
        statistics=x["source_stats"],
        connection=result,
        inverse_fixture=inverse(),
        economics=False,
        registered=False,
        trial_delta=0,
        limitations=[
            "single BTC slice",
            "bar availability emulated, not production PIT",
            "frozen EQ1 weights, no feature refit",
            "synthetic rules, cash, fee, funding and tier",
        ],
    )
    ident = digest(canon(body))
    rid = str(uuid.uuid5(uuid.NAMESPACE_URL, "QFOS-R1/" + ident))
    root = R / "private/isolated_evidence"
    path = root / "submissions/audit" / (rid + ".json")
    # Keep first local completion timestamp across restarts.
    at = (
        load(path)["completed_at_utc"]
        if path.exists()
        else now().replace("+00:00", "Z")
    )
    record = dict(
        schema_version=contract["contract"],
        track="audit",
        run_id=rid,
        task_id=contract["task_ids"]["audit"],
        kind="worker_submission",
        scheduled_for_utc=at,
        completed_at_utc=at,
        source_chat_id=None,
        run_status="completed",
        report_kind="summary_only",
        report_text="Isolated R1 interface check. No trading, trial or registration.",
        report_truncated=False,
        verdict="NOT_EVALUATED",
        experiments=[
            dict(
                experiment_id="R1_" + ident,
                stage="code_audit",
                parent_experiment_id=q21,
                verdict="NOT_EVALUATED",
                trial_count=0,
            )
        ],
        artifacts=[
            dict(
                name="adapter_receipt",
                kind="audit",
                sha256=ident,
                availability="reference_only",
            )
        ],
        redactions=[],
        limitations=body["limitations"],
    )
    jsonschema.validate(record, schema, format_checker=jsonschema.FormatChecker())
    state = publish_local(path, canon(record))
    valid, h = evidence.validate(path, root, contract)
    check(valid == record and h == sha(path), "evidence validator")
    audit = dict(
        sha256=ident,
        receipt_sha256=h,
        id=rid,
        validation="schema + upstream validate",
        state=state,
        utc=now(),
        pid=os.getpid(),
    )
    with (R / "logs/restarts.jsonl").open("ab") as log:
        log.write(canon(audit) + b"\n")
    doc(
        "END_TO_END_SMOKE_RECEIPT.json",
        json.dumps(
            dict(
                body=body,
                body_sha256=ident,
                local_record_sha256=h,
                run_id=rid,
                authority=AUTH,
            ),
            default=str,
            indent=2,
        )
        + "\n",
    )
    print(state, rid, h)


if __name__ == "__main__":
    run()
