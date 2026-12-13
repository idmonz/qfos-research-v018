"""Offline task entry point. Pinned records and optional Quant token-search backend."""

from pathlib import Path
import argparse, json, sys, hashlib, re, subprocess, importlib.util, csv

D = Path(__file__).resolve().parent


def get(name):
    return json.loads((D / (name + ".json")).read_bytes())


def check(ok, n):
    if not ok:
        raise ValueError(n)


def pin(node, root=None):
    p = (root or D.parents[1] / "QFOS_Foundation/private/integrated") / node["id"]
    if p.exists():
        check(
            hashlib.sha256(p.read_bytes()).hexdigest() == node["sha256"],
            "pinned module drift " + node["id"],
        )
        return p


def retrieve(records, query):
    if not records:
        return []
    mod = next(
        a
        for a in get("QFOS_RESEARCH_FRONTIER_INDEX")["modules"]
        if a["id"] == "quant112/src/memory/index.py"
    )
    src = pin(mod)
    # Never import a source solely on a branch name or a self-reported digest.
    check(
        mod["sha256"]
        == "7bdc026dde1da22211e03ae0050e53ac71432d5187b389ac3e957d2c0b8d6b13",
        "memory pin",
    )

    def body(x):
        return json.dumps(x, ensure_ascii=False, sort_keys=True)

    tokens = lambda q: set(re.findall(r"[\w-]{2,}", q.lower()))
    if src and re.search("[A-Za-z0-9_-]{2,}", query):
        spec = importlib.util.spec_from_file_location("_qfos_quant112", src)
        impl = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = impl
        spec.loader.exec_module(impl)
        docs = [
            impl.MemoryDocument.create(
                hypothesis_id="ENTRY" + str(i),
                title="QFOS",
                content=body(x),
                status="draft",
                artifact_identities=("offline",),
            )
            for i, x in enumerate(records)
        ]

        class Reader(impl.ResearchMemory):
            def read_all(self):
                return tuple(docs)

        hit = Reader().search(query, limit=len(docs))
        ranking = {x.document.content: x.score for x in hit}
    else:
        ranking = {}

    def score(x):
        b = body(x)
        direct = query.lower() in b.lower()
        return int(direct) * 20 + ranking.get(b, len(tokens(b) & tokens(query)))

    return (
        sorted([r for r in records if score(r) > 0], key=score, reverse=True)
        if query
        else records
    )


def regression(repo, branch, old, new, projects=None):
    reasons = []
    if old != new:
        reasons.append("HEAD_DRIFT_REVIEW")
    if (
        repo == "quant"
        and branch == "integration/research-foundation"
        and projects is not None
        and "ruff==0.16.0" not in projects
    ):
        reasons.append("RUFF_PIN_LOST")
    return reasons


def audit():
    f = get("QFOS_RESEARCH_FRONTIER_INDEX")
    g = get("GIT_RESEARCH_GRAPH")["core"]
    check(
        all(
            a["status"] == "VERIFIED_REUSABLE" and a["sha256"] and a["blob"]
            for a in f["modules"]
        ),
        "module",
    )
    check(
        not any(a["status"] == "PROTECTED" and a["paths"] for a in f["assets"]),
        "sealed",
    )
    check(
        all(set(x["branches"].values()) <= set(x["trees"]) for x in g.values()),
        "tree gap",
    )
    check(
        all(
            p in d["ancestry"]
            for d in g.values()
            for a in d["ancestry"].values()
            for p in a
        ),
        "missing parent",
    )
    r = get("EXACT_SHA_CI_RECEIPT")
    check(
        g["quant"]["branches"]["integration/research-foundation"] == r["pin"]["commit"],
        "Quant head drift",
    )
    check(
        len(r["49084164008"]) == 2
        and all(j["conclusion"] == "success" for j in r["49084164008"]),
        "job",
    )
    check(
        sha(D / "Q23_PREREGISTRATION.json")
        == "344cbe74d7fc063a3c3998a8c8d3eaab49cb1e336a9cda4664ab32a7023d714c",
        "registration",
    )
    prev = get("Q23_PREREGISTRATION")["Q22"]["Q22_LOCAL_TRIAL_LEDGER.jsonl"]
    for j, l in enumerate(
        (D / "Q23_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines(), 1
    ):
        a = json.loads(l)
        check(a["previous"] == prev and a["seq"] == j and a["authority"] == 0, "chain")
        prev = hashlib.sha256(l).hexdigest()
    check(
        j == 343
        and prev == "f7f3372a144cf2212e46dfe767550217995076c09103a8c47c6f3e7727fb1e00",
        "ledger extent",
    )
    check(not any(x.get("screen") for x in get("Q23_STATS").values()), "decision drift")
    return dict(
        records=j,
        hash=prev,
        modules=len(f["modules"]),
        branches=sum(len(v["branches"]) for v in g.values()),
        mode="OFFLINE ONLY",
    )


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def search(cmd, q, limit=5):
    idx = get("QFOS_RESEARCH_FRONTIER_INDEX")
    catalogs = dict(
        solution="HISTORICAL_SOLUTION_REGISTRY",
        method="RESEARCH_METHODOLOGY_REGISTRY",
        failure="FAILURE_MEMORY",
        lineage="ECONOMIC_MECHANISM_LINEAGE",
        portfolio="PORTFOLIO_RESEARCH_REGISTRY",
        mechanism="QFOS_BREAKTHROUGH_AND_FAILURE_MAP",
    )
    if cmd == "verify":
        return audit()
    if cmd == "update":
        before = get("GIT_RESEARCH_GRAPH")["core"]
        for n in ["refresh.py", "related.py", "frontier.py"]:
            subprocess.run([sys.executable, "-B", str(D / n)], check=True)
        after = get("GIT_RESEARCH_GRAPH")["core"]
        report = []
        for repo, r in after.items():
            for b in set(r["branches"]) | set(before[repo]["branches"]):
                old = before[repo]["branches"].get(b)
                new = r["branches"].get(b)
                project = None
                if repo == "quant" and b == "integration/research-foundation" and new:
                    project = subprocess.check_output(
                        [
                            "gh",
                            "api",
                            "repos/idmonz/quant_alpha_local_bootstrap/contents/pyproject.toml?ref="
                            + new,
                            "-H",
                            "Accept: application/vnd.github.raw+json",
                        ]
                    ).decode()
                alerts = regression(repo, b, old, new, project)
                if alerts:
                    report.append(
                        dict(repo=repo, branch=b, old=old, new=new, alerts=alerts)
                    )
        (D / "internal/latest_alerts.json").write_text(json.dumps(report))
        return report
    if cmd == "start":
        return {
            s: search(s, q, 2)
            for s in [
                "solution",
                "frontier",
                "method",
                "failure",
                "lineage",
                "portfolio",
                "mechanism",
            ]
        } | {
            "preflight": audit(),
            "rules": [
                "prior duplicate and negative evidence first",
                "registered comparisons only",
                "no sealed data or live authority",
            ],
        }
    if cmd in catalogs:
        records = get(catalogs[cmd])
    elif cmd == "frontier":
        records = idx["modules"]
    elif cmd == "branch":
        records = [n for n in idx["assets"] if n["status"] != "PROTECTED"]
    elif cmd == "pr":
        k, n = q.split("#")
        g = get("GIT_RESEARCH_GRAPH")["core"][k]
        item = g["pr"][n]
        h = item["head_sha"]
        return item | dict(
            parents=g["ancestry"].get(h),
            tree=g["trees"].get(h),
            ci=g["ci_by_sha"].get(h),
        )
    elif cmd == "history":
        return get("HISTORICAL_CONCORDANCE")["reports"][q.zfill(2)]
    else:
        raise ValueError(cmd)
    found = retrieve(records, q)
    return sorted(
        found,
        key=lambda r: (
            0
            if q.upper() in [str(r.get(f, "")).upper() for f in ["id", "model", "arm"]]
            else 1
        ),
    )[:limit]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd")
    p.add_argument("query", nargs="?", default="")
    p.add_argument("--limit", type=int, default=5)
    a = p.parse_args()
    print(json.dumps(search(a.cmd, a.query, a.limit), ensure_ascii=False, indent=2))
