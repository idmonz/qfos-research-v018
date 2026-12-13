from boot import *
import ast

checkdisk()
inputs = {}
files = [
    R / "QFOS_Foundation_R1_Review.zip",
    F / "QFOS_Foundation_Review.zip",
    F / "vault/QFOS_Research_v0.21_overlay.zip",
    F / "inputs/QFOS_Consolidation_Foundation/CODEX_Q22_REVISED_PROMPT_KO.md",
    DL / "QFOS_Consolidation_Foundation.zip",
    DL / "CODEX_Q22_CONVERGENCE_START_KO.md",
]
for p in files:
    inputs[
        p.relative_to(W).as_posix() if p.is_relative_to(W) else "Downloads/" + p.name
    ] = sha(p)
check(
    sha(files[0]) == "03aa25d821151961e11e25b3ab68ffb2c2d77d02acc315796cd8872d70ba1585",
    "R1 ZIP",
)
with zipfile.ZipFile(files[0]) as z:
    check(z.testzip() == None and len(load(R / "SHA256.json")) == 57, "CRC")
    for p, h in load(R / "SHA256.json").items():
        check(sha(R / p) == digest(z.read(p)) == h, p)
for n in [*R.glob("*.py"), *R.glob("logs/*")]:
    if n.is_file():
        inputs[n.relative_to(W).as_posix()] = sha(n)
s = load(R / "END_TO_END_SMOKE_RECEIPT.json")
check(
    digest(
        json.dumps(
            s["body"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    )
    == s["body_sha256"],
    "smoke",
)
for n in [files[1], files[2], files[4]]:
    check(sha(n) == load(R / "INTAKE.json")["packages"][n.name]["sha256"], "parent")
check(
    sha(files[3])
    == load(F / "inputs/QFOS_Consolidation_Foundation/SHA256.json")[files[3].name],
    "contract",
)
check(git("research", "rev-parse", "refs/sealed/q21").decode().strip() == q21, "parent")
c = load(R / "APPROVED_SOURCE_UNITS.json")
pins = {}
for k, x in c["units"].items():
    check(
        git(k + "-review", "rev-parse", "refs/check/verified").decode().strip()
        == x["commit"],
        "candidate",
    )
    pins[k] = [x["commit"], x["parent"]]
check(
    git("evidence", "rev-parse", "refs/snapshot/heads/main").decode().strip()
    == c["evidence_anchor"],
    "evidence",
)
pins["evidence"] = [c["evidence_anchor"]]
pins["research"] = [q21, git("research", "rev-parse", q21 + "^").decode().strip()]
locked = {}
objects = {}
for x in load(R / "Q22_DATA_AND_STRATEGY_READINESS.json")["candidates"]:
    for field in [
        "implementation_or_partial_component",
        "data_contract_or_source",
        "historical_evidence",
        "falsification_sources",
    ]:
        for f in x[field]:
            k, h, p = f["repo"], f["commit"], f["path"]
            b = blob(k, h, p)
            check(digest(b) == f["sha256"], p)
            objects[h + ":" + p] = dict(
                **f,
                permission="READ_ONLY_INTERNAL",
                parent=git(k, "show", "-s", "--format=%P", h).decode().strip(),
            )
for p in [
    *[
        (P / "package/code" / n)
        for n in [
            "collect.py",
            "dataset_v11.py",
            "replay.py",
            "c7_replay_v11.py",
            "independent_v11.py",
            "c12_portfolio.py",
        ]
    ],
    *list((P / "package/datasets/C8/perp").rglob("*")),
    P / "package/results/C7_full/10bp_lag1.json.gz",
    P / "overlays/v0.20/receipts/private_hashes.json",
    P / "overlays/v0.20/metrics.csv",
    P / "overlays/v0.20/tools/daily.py",
    V / "execution_clock.csv",
    V / "capacity_repair.csv",
    V / "receipts/cashflow_hashes.csv",
    V / "prototype/q21_audit.py",
]:
    if not p.is_file():
        continue
    path = (
        p.relative_to(P).as_posix()
        if p.is_relative_to(P)
        else "overlays/v0.21/" + p.relative_to(V).as_posix()
    )
    b = blob("research", q21, path)
    check(b == p.read_bytes(), path)
    locked[p.relative_to(W).as_posix()] = sha(p)
    objects[q21 + ":" + path] = dict(
        git_blob=hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest(),
        sha256=sha(p),
        permission="READ_ONLY_INTERNAL",
    )
fn = "daily_10bp_lag1.npz"
orig = W / ".qfos_v020_work" / fn
check(
    sha(orig) == load(P / "overlays/v0.20/receipts/private_hashes.json")[fn]["sha256"],
    "ledger",
)
for path in [orig, W / ".qfos_v021_work/repro" / fn]:
    locked[path.relative_to(W).as_posix()] = sha(path)
env = {
    n: importlib.metadata.version(n)
    for n in ["numpy", "scipy", "pandas", "pytest", "ruff", "isal", "jsonschema"]
}
put("requirements.txt", "".join(k + "==" + v + "\n" for k, v in env.items()))
lock = dict(
    pins=pins,
    local_files=locked,
    source=objects,
    inputs=inputs,
    python=sys.version.split()[0],
    versions=env,
    access="offline read-only, no redistribution of upstream data",
    authority=AUTH,
)
once("Q22_SOURCE_LOCK.json", lock)
if not (D / "Q22_INTAKE.json").exists():
    once(
        "Q22_INTAKE.json",
        dict(
            time=utc(),
            q21=q21,
            R1_entries=57,
            smoke=s["body_sha256"],
            source=sha("Q22_SOURCE_LOCK.json"),
            disk_free=shutil.disk_usage(W).free,
            minimum_free=12 * 2**30,
            prior_tests_repeated=0,
            M3_batches_read=0,
            authority=AUTH,
        ),
    )
print("verified", len(objects), env)
