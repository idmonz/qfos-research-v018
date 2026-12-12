"""Compute isolated v0.10 checkpoints and merge them for the original runner.

The runner owns the final summary and manifest. Stop it before merging. Workers
use the same inputs, replay function, diagnostic calls and serialization as its
ordinary checkpoint branch.
"""

import argparse
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

from collect import canon, load, put, sha
from dataset_v10 import perp_input
from dataset_v11 import verify
from evidence_v11 import factor_diagnostic
from replay_v10 import json_ready, replay_v10


def checkpoint(config, job, data, scratch):
    run_id = sha(canon(config | job))
    dest = scratch / (run_id + ".json.gz")
    receipt_path = scratch / (run_id + ".json")
    if receipt_path.exists():
        receipt = load(receipt_path)
        if receipt == {"job": job, "sha256": sha(dest.read_bytes())}:
            return run_id, job
        raise ValueError(f"invalid checkpoint: {run_id}")
    source, buy = perp_input({s: data[s] for s in job["symbols"]})
    result = replay_v10(source, buy, config["start"], config["end"], job["cost"], job["lag"], config["hmm"])
    diagnostics = {}
    for model in ("T30", "LSC", "FAM_EW", "ERC_SAFE", "RESID_BN", "C_HMM"):
        try:
            diagnostics[model] = factor_diagnostic([x["ret"] for x in result["ledger"][model][1:]],
                                                   result["factor_series"])
        except (ValueError, KeyError) as error:
            diagnostics[model] = {"blocked": str(error)}
    result["dynamic_attribution"] = diagnostics
    payload = gzip.compress(canon(json_ready(result)), mtime=0)
    put(dest, payload)
    put(receipt_path, canon({"job": job, "sha256": sha(payload)}))
    return run_id, job


def compute(manifest, scratch, workers):
    panel, source = verify(ROOT / "datasets/C8/perp")
    config = manifest["config"]
    if not config["loo"] or not config["hmm"] or config["dataset_id"] != source["dataset_id"]:
        raise ValueError("expected full HMM plus LOO configuration")
    jobs = [dict(group="ALL", symbols=list(panel), cost=c, lag=l)
            for c, l in ((0, 0), (10, 0), (20, 0), (40, 0), (10, 1))]
    jobs.extend(dict(group="LOO_"+symbol, symbols=[s for s in panel if s != symbol], cost=10, lag=0)
                for symbol in panel)
    scratch.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(checkpoint, config, job, panel, scratch) for job in reversed(jobs)
                   if sha(canon(config | job)) not in manifest["runs"]]
        for future in as_completed(futures):
            run_id, job = future.result()
            print(json.dumps({"run_id": run_id, "job": job}), flush=True)


def merge(manifest, scratch, folder):
    if manifest["status"] != "INCOMPLETE" or manifest["authority"] != 0:
        raise ValueError("merge requires a stopped incomplete run")
    config = manifest["config"]
    additions = []
    matched_existing = []
    for path in sorted(scratch.glob("*.json")):
        run_id = path.stem
        record = load(path)
        payload = (scratch / (run_id + ".json.gz")).read_bytes()
        if sha(canon(config | record["job"])) != run_id or sha(payload) != record["sha256"]:
            raise ValueError(f"invalid worker output: {path.name}")
        ledger = json.loads(gzip.decompress(payload))
        if len(ledger["ledger"]) != 41 or ledger["days"] != 1065 or ledger["authority"] != 0:
            raise ValueError(f"incomplete worker output: {path.name}")
        target = folder / (run_id + ".json.gz")
        if run_id in manifest["runs"]:
            if manifest["runs"][run_id] != record or sha(target.read_bytes()) != record["sha256"]:
                raise ValueError(f"overlapping worker disagrees with the original runner: {run_id}")
            matched_existing.append(run_id)
            continue
        if target.exists() and sha(target.read_bytes()) != record["sha256"]:
            raise ValueError(f"unregistered ledger differs: {run_id}")
        if not target.exists():
            put(target, payload)
        additions.append(run_id)
        manifest["runs"][run_id] = record
    put(folder / "manifest.json", canon(manifest))
    print(json.dumps({"status": "CHECKPOINTS_MERGED", "authority": 0, "existing_overlap": matched_existing,
                      "added": additions, "available": len(manifest["runs"])}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("compute", "merge"))
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    folder = ROOT / "results/v010_long"
    manifest = load(folder / "manifest.json")
    if args.command == "compute":
        compute(manifest, args.scratch, args.workers)
    else:
        merge(manifest, args.scratch, folder)
