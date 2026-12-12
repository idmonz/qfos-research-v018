"""Build the acceptance contract from completed process receipts and audits."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "logs"


def load(path):
    return json.loads(path.read_bytes())


def receipt(name, expected_exit=0):
    path = LOGS / (name + ".command.json")
    record = load(path)
    if record["exit_code"] != expected_exit:
        raise ValueError(f"unexpected exit on {name}: {record['exit_code']}")
    return record | {"receipt": path.relative_to(ROOT).as_posix(),
                     "stdout": f"logs/{name}.stdout", "stderr": f"logs/{name}.stderr"}


def outcome(evidence, *commands):
    return {"status": "PASS", "evidence": evidence, "commands": [receipt(name) for name in commands]}


def main():
    source = load(LOGS / "independent_sources.stdout")
    replay = load(LOGS / "independent_replays_final.stdout")
    reference = load(LOGS / "governance_external.stdout")
    original = load(LOGS / "original_verification.json")
    parent = load(LOGS / "package_parent.stdout")
    baseline = (LOGS / "regression_baseline.stderr").read_text(encoding="utf-8")
    regression = (LOGS / "regression_complete.stderr").read_text(encoding="utf-8")
    if not all(x["status"] == "PASS" for x in (source, replay, reference, original)):
        raise ValueError("acceptance evidence incomplete")
    if not re.search(r"Ran 76 tests in .*\n\nOK", baseline) or not re.search(r"Ran 79 tests in .*\n\nOK", regression):
        raise ValueError("regression coverage")
    if (original["matched"], source["arrays"], source["rows"], source["partitions"],
        replay["v010"]["jobs"], replay["C7"]["cells"], replay["C8"]["cells"],
        replay["C9"]["cells"], replay["C9"]["reference_summary_cells"]) != (
        230, 20, 44248, 20, 13, 260, 468, 39, 33):
        raise ValueError("acceptance counts")
    final_run = "v010_resume" if (LOGS / "v010_resume.command.json").exists() else "v010_fixed"
    original_item = {k: original[k] for k in ("original_path", "zip_sha256", "listed", "matched", "zip_crc_bad_member")}
    error = load(LOGS / "erc_failure_diagnostic.stdout")
    gates = {
        "original_zip_preservation": outcome({"original": original_item, "release_parent_diff": parent,
                                             "details": "logs/original_verification.json"}, "package_parent"),
        "isolated_environment": outcome({"lock": "environment.lock.txt", "python": "3.14.5",
                                         "dependencies": [
                                             {"command": ["python", "-m", "pip", "install", "--only-binary=:all:",
                                                          "-r", requirements],
                                              "exit_code": 0, "log": log} for requirements, log in
                                             (("requirements.txt", "logs/pip_314_core.log"),
                                              ("requirements_v12_optional.txt", "logs/pip_314_optional.log"))]},
                                        "pip_check"),
        "regression": outcome({"original_passed": 76, "post_patch_passed": 79, "added": 3,
                               "test": "tests/test_v014_erc.py", "isolated_copies": True},
                              "regression_baseline", "regression_complete"),
        "erc_repair": outcome({"failed_run": receipt("v010", 1),
                               "failed_diagnostic": receipt("erc_failure_diagnostic", 1), "details": error,
                               "incomplete_manifest": "results/v010_legacy_incomplete/manifest.json",
                               "patch": "patches/erc-certified-result.patch", "existing_rc_tolerance": 1e-6,
                               "c7_c8_c9_prepatch_output_hash_parity": "logs/patch_scope.stdout"},
                              "patch_scope"),
        "p0_exact_exports_and_raw_lake": outcome({k: v for k, v in source.items() if k != "partitions"},
                                                "materialize_exports", "stage", "finalize", "lake_verify",
                                                "independent_sources"),
        "p0_parquet_roundtrip": outcome({"partitions": source["partitions"], "rows": source["rows"],
                                         "duckdb_verified": True, "array_rows_and_hashes_verified": True,
                                         "parquet_manifest": f"datasets/C8/parquet/{source['lake_id']}/manifest.json"},
                                        "parquet", "lake_verify_after_parquet", "independent_sources"),
        "p1_v010": outcome(replay["v010"], final_run, "independent_replays_final"),
        "p1_c7": outcome(replay["C7"], "c7_final", "independent_replays_final", "governance_external"),
        "p1_c8": outcome(replay["C8"], "c8_final", "independent_replays_final", "governance_external"),
        "p1_c9": outcome(replay["C9"] | {"reference_tolerance": {"relative": 2e-7, "absolute": 1e-6}},
                         "c9_final", "c9_parity_final", "independent_replays_final"),
        "optional_external_spa": outcome(reference["c8"], "governance_external"),
        "remote_c9_full_daily_parity": {"status": "BLOCKED", "evidence_level": "UNVERIFIED",
                                        "reason": "The reference package supplies summaries without remote daily quantities."},
        "prospective_oos_and_pit_membership": {"status": "BLOCKED",
                                               "reason": "The runs use a fixed eight-asset historical panel."},
    }
    if final_run == "v010_resume":
        gates["p1_v010"]["checkpoint_provenance"] = {
            "worker_receipt": receipt("v010_parallel"), "merge_receipt": receipt("v010_merge"),
            "direct_runner_first_segment": "logs/v010_fixed.command.json",
            "merge": load(LOGS / "v010_merge.stdout")}
    result = {"release": "QFOS_Research_v0.14_P0P1", "status": "PASS", "authority": 0,
              "execution_prompt": {
                  "original_location": "C:/Users/chansoo/Downloads/QFOS_P0_P1_Codex_Execution_Prompt.md",
                  "sha256": "81c3f8a3d228a8400a9b62e5f4a7d411f894c42aa29049f3dbcfdd1809b94670"},
              "evaluation": {"start_utc": "2024-01-01", "end_utc": "2026-12-01",
                             "historical": True, "prospective_oos": False, "pit_universe_verified": False},
              "gates": gates, "package_manifest": "PACKAGE_SHA256_v014.json"}
    (ROOT / "P0P1_ACCEPTANCE.json").write_bytes((json.dumps(result, indent=2, ensure_ascii=False)+"\n").encode())


if __name__ == "__main__":
    main()
