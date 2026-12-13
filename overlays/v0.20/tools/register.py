"""Build append-only isolated research registry and publicable aggregate receipts."""

from shared import *
import pandas as pd, numpy as np, platform
from importlib.metadata import version


def register(d):
    o = d / "results"
    cfg = load(P / "design.json")
    rows = []

    def add(cell, source, status):
        rows.append(
            dict(
                trial_id="ASTRA20." + cell,
                lineage=source,
                status=status,
                authority=0,
                formal_T1=False,
            )
        )

    add("C18A.original", "C7/C12B/JS", "REPLAY_PARITY_BLOCKED")
    add("C18A.Python", "C7/C12B", "LEGACY_PARITY_ONLY")
    add("C15A.audit", "Q19", "REPLAY_ONLY")
    add("C15B.audit", "Q19", "REPLAY_ONLY")
    add("C15B.August", "first V3 root", "QA_ONLY")
    add("TCA", "C15B", "DIAGNOSTIC_ONLY")
    add("refill", "C15B", "POST_RUN_DESCRIPTIVE")
    metrics = pd.read_csv(o / "metrics.csv")
    pairs = pd.read_csv(o / "comparison.csv")
    for r in metrics.itertuples():
        add(
            f"daily.{r.case}.{r.model}",
            "C7/C12B/EQ1-MPC" if r.model in ["MPC", "ROBUST", "SHRINK"] else "C7/C12B",
            (
                "CONTROL"
                if r.model in cfg["daily"]["baselines"]
                else "RETAIN_NEGATIVE" if r.model == "MPC" else "INCONCLUSIVE"
            ),
        )
    for r in pairs.itertuples():
        add(f"compare.{r.case}.{r.model}.{r.ref}.{r.mode}", "C7/C12B", "NO_HOLM_GAIN")
    for bp in (0, 10, 20, 40):
        add(f"carry.{bp}", "C01/C04/C13", "INCONCLUSIVE_EXECUTION")
    variants = [
        "state",
        "persistence",
        "lag",
        "OFI",
        "MLOFI",
        "full",
        "shuffled",
        "block",
    ]
    for k in ["av", "T"]:
        for h in cfg["micro"]["horizons_ms"]:
            for model in variants:
                add(
                    f"micro.{k}.{h}.{model}",
                    "C15A/B",
                    (
                        "POWER_BLOCKED"
                        if h >= 60000
                        else "INCONCLUSIVE" if k == "av" else "ORACLE_DIAGNOSTIC"
                    ),
                )
    for name, reason in [
        ("L3", "CLOCK_POWER"),
        ("C11-03", "ETF_PIT"),
        ("C11-04", "TOKEN_PIT"),
        ("G01", "QUEUE"),
        ("V01", "QUOTES"),
        ("F2", "DELAY"),
        ("global_DSR", "LINEAGE"),
        ("prospective", "QUANT"),
    ]:
        add(name, "C5/C11/Q19", reason + "_BLOCKED")
    df = pd.DataFrame(rows)
    check(
        df.trial_id.is_unique and len(pairs) == 665 and pairs.holm.min() > 0.05,
        "registry",
    )
    df.to_csv(o / "trial_registry_delta.csv", index=False)
    df[df.status.str.contains("BLOCKED|NEGATIVE|INCONCLUSIVE")].to_csv(
        o / "fail_blocked.csv", index=False
    )
    parity = load(d / "parity.json")
    parity.pop("mechanical_sensitivities")
    dump(o / "legacy_parity.json", parity)
    repeat = {f.name: sha(f) for f in sorted((d / "repeat/results").glob("*"))}
    check(
        len(repeat) == 7 and all(sha(o / k) == v for k, v in repeat.items()), "repeat"
    )
    env = {
        k: version(k)
        for k in [
            "numpy",
            "pandas",
            "scipy",
            "clarabel",
            "sortedcontainers",
            "orjson",
            "pyarrow",
        ]
    }
    tests = {}
    for name, count in [("v18_repeat", 92), ("v19", 7), ("v20", 13)]:
        f = d / (name + ".log")
        log = f.read_text(encoding="utf-8-sig")
        check(f"Ran {count} tests" in log and "\nOK\n" in log, "test record " + name)
        tests[name] = dict(count=count, log_sha256=sha(f))
    dump(
        o / "replication.json",
        dict(
            repeat=repeat,
            packages=env,
            python=platform.python_version(),
            tests=tests,
            initial_q18_import_errors=["c10_attribution", "c12_portfolio"],
            remedy="Set PYTHONPATH to disposable code directory. No original edited.",
        ),
    )
    files = []
    for glob in [
        "batch=*/*.parquet",
        "*.npz",
        "*.npy",
        "*.parquet",
        "*.tar",
        "*.zip",
        "*.CHECKSUM",
        "*-USD-*.json",
        "rebuilt/export_manifest.json",
        "early_projection/export_manifest.json",
        "quality.json",
        "catalog.json",
        "spot.json",
        "wire.json",
        "parity.json",
        "cancel.json",
        "early.json",
        "protocol.md",
    ]:
        files.extend(d.glob(glob))
    dump(
        o / "private_hashes.json",
        {
            f.relative_to(d).as_posix(): dict(bytes=f.stat().st_size, sha256=sha(f))
            for f in sorted(files)
        },
    )


if __name__ == "__main__":
    register(Path(sys.argv[1]))
