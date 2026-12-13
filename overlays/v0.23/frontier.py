"""Extend Foundation branch catalog and receipts with commit and module-level views."""

from refresh import *
import gzip, collections

deny = re.compile(
    r"(?i)(?:^|[/_.-])r6(?:[/_.-]|$)|hold.?out|sealed|protected|private.key|credentials?|secret|\.env|(^|/)raw/"
)


def blob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()


def trees(k, shas):
    p = old.dst(k)
    out = (
        sp.check_output(
            ["git", "-C", str(p), "cat-file", "--batch-check=%(objectname)"],
            input="".join(h + "^{tree}\n" for h in shas).encode(),
        )
        .decode()
        .splitlines()
    )
    return {h: v for h, v in zip(shas, out) if len(v) == 40}


def main():
    g = read(I / "graph.json")
    core = g["core"]
    lookup = {v["repo"]: k for k, v in core.items()}
    catalog = old.load("RESEARCH_ASSET_CATALOG.json")
    modules = []
    assets = []
    graph = {}
    agents = {}
    for k, d in core.items():
        p = old.dst(k)
        nodes = dict(d["parents"])
        tips = list(
            dict.fromkeys(
                [
                    *d["branches"].values(),
                    *d["local"].values(),
                    *[a["head_sha"] for a in d["prs"].values()],
                ]
            )
        )
        tr = trees(k, tips)
        changes = d["delta_from_foundation"]
        tr.update({v["after"]: v["tree"] for v in changes.values()})
        # Close the changed ancestry only. No checkout or file access.
        if k == "research":
            h = old.q21
            raw = command(
                "git", "-C", str(p), "show", "-s", "--format=%T %P", h
            ).split()
            tr[h] = raw[0]
            nodes[h] = raw[1:]
        missing = {x for v in nodes.values() for x in v if x not in nodes}
        queue = list(missing)
        while queue:
            h = queue.pop()
            if h in nodes:
                continue
            obj = api(d["repo"], "/git/commits/" + h)
            tr[h] = obj["tree"]["sha"]
            nodes[h] = [v["sha"] for v in obj["parents"]]
            queue.extend(x for x in nodes[h] if x not in nodes)
        ci = collections.defaultdict(collections.Counter)
        for run in d["ci"]:
            ci[run["head_sha"]][run["conclusion"] or "pending"] += 1
        # Metadata only for restricted refs. No fetch or content traversal.
        graph[k] = dict(
            repo=d["repo"],
            ancestry=nodes,
            trees=tr,
            branches=d["branches"],
            local=d["local"],
            pr=d["prs"],
            tags=d["tags"],
            releases=d["releases"],
            ci_by_sha=ci,
            artifacts=d["artifacts"],
            bundle=d["bundle_sha256"],
            recovery_refs=len(d["archived_refs"]),
            snapshot_delta=changes,
            removed=d["removed_since_foundation"],
        )
        for a in catalog:
            if a["repository"] != d["repo"]:
                continue
            h = a["tip_sha"]
            n = a["branch"]
            locked = bool(deny.search(n))
            locs = a["locations"]
            paths = (
                []
                if locked
                else [
                    q
                    for typ in ["code", "test", "doc", "ledger", "evidence", "workflow"]
                    for q in locs.get(typ, [])[:2]
                    if not deny.search(q)
                    and not re.search("(?i)key|token|pem|passw", q)
                ]
            )
            idx = F / a["file_index"]
            ident = {}
            if not locked:
                with gzip.open(idx, "rt", encoding="utf8") as f:
                    for row in f:
                        header, _, q = row.rstrip().partition("\t")
                        if q in paths or q == "AGENTS.md":
                            ident[q] = header.split()[-1]
            if "AGENTS.md" in ident:
                agents.setdefault((k, ident["AGENTS.md"]), h)
            assets.append(
                dict(
                    repo=k,
                    branch=n,
                    scope=a["scope"],
                    commit=h,
                    tree=tr.get(h),
                    parents=a["parents"],
                    pr=a["pr_numbers"],
                    domain=a["family"],
                    paths=ident,
                    complete_index_sha256=a["manifest_sha256"],
                    CI=ci.get(h, {}),
                    dependencies="see Foundation metadata and unit receipts",
                    operation=a["operating_dependency"],
                    result=None,
                    usage="lookup only, pin module before reuse",
                    status="PROTECTED"
                    if locked
                    else "RESEARCH_REFERENCE"
                    if ident
                    else "UNKNOWN",
                    conflict="diverged"
                    if n in d["branches"] and d["branches"][n] != h
                    else "unassessed",
                )
            )
        for n, h in d["branches"].items():
            if any(
                a["commit"] == h
                and a["branch"] == n
                and a["scope"] == "remote"
                and a["repo"] == k
                for a in assets
            ):
                continue
            assets.append(
                dict(
                    repo=k,
                    branch=n,
                    scope="remote-delta",
                    commit=h,
                    tree=tr.get(h),
                    parents=nodes.get(h),
                    pr=[int(i) for i, x in d["prs"].items() if x["head_sha"] == h],
                    domain="delta",
                    operation="UNKNOWN",
                    paths={},
                    CI=ci.get(h, {}),
                    status="PROTECTED" if deny.search(n) else "VALIDATION_BLOCKED",
                    usage="review delta before use",
                    result=None,
                )
            )
    contracts = []
    for (k, b), h in agents.items():
        content = sp.check_output(["git", "-C", old.dst(k), "cat-file", "blob", b])
        rules = content.decode(errors="replace")
        contracts.append(
            dict(
                repo=k,
                blob=b,
                example=h,
                sha256=hashlib.sha256(content).hexdigest(),
                topics=[
                    v
                    for v in [
                        "memory",
                        "research",
                        "lineage",
                        "trial",
                        "prereg",
                        "deploy",
                        "authority",
                        "dry-run",
                        "test",
                        "Pine",
                        "CI",
                    ]
                    if re.search(v, rules, re.I)
                ],
            )
        )
    for k, entry in old.load("SOURCE_TO_INTEGRATION_MAP.json").items():
        for a in entry["files"]:
            n = a["source_path"]
            u = a["unit"]
            if n.endswith("__init__.py") or deny.search(n):
                continue
            path = F / "private/integrated" / u / n
            check = old.load(a["test"])
            ok = (
                sha(path) == a["sha256"]
                and blob(path.read_bytes()) == a["git_blob"]
                and check["pytest"]["exit"] == 0
            )
            assert ok
            num = int(re.search("[0-9]+", u)[0])
            modules.append(
                dict(
                    id=u + "/" + n,
                    repo=k,
                    pr=num,
                    commit=a["source_sha"],
                    branch=old.pr(k, num)["head"],
                    path=n,
                    blob=a["git_blob"],
                    sha256=a["sha256"],
                    validation=a["test"],
                    status="VERIFIED_REUSABLE",
                    scope="byte and unit-suite checked, offline component only",
                    destination=a["destination"],
                    domain=u,
                )
            )
    for n, role in [
        ("account.py", "accounting"),
        ("evaluate.py", "portfolio metrics"),
        ("native.py", "pine verification"),
        ("adapters.py", "execution fixture"),
    ]:
        p = D.parent / "v0.22" / n
        assert sha(p) == read(p.parent / "SHA256.json")[n]
        modules.append(
            dict(
                id="Q22/" + n,
                repo="research",
                branch="research/v022-convergence",
                commit="6938780b6242e6ccee0806838df5a73c50212b87",
                path="overlays/v0.22/" + n,
                blob=blob(p.read_bytes()),
                sha256=sha(p),
                pr=5,
                status="VERIFIED_REUSABLE",
                domain=role,
                validation="Q22_REPLAY_CHECK.json and Q23 daily parity where applicable",
                scope="offline",
            )
        )
    save(
        D / "GIT_RESEARCH_GRAPH.json",
        dict(
            core=graph,
            time=g["time"],
            boundary="metadata as of refresh. Non-current sealed and archived refs stay in local recovery map. See separate publication receipt for later pushes.",
        ),
    )
    for n, desc in [
        ("experiment.py", "portfolio additions replacements and risk"),
        ("independent.py", "inventory verification"),
    ]:
        path = D / n
        h = "1c5da77f7c30f7c7fa8ad80465b20eedde1da8eb"
        remote = "overlays/v0.23/" + n
        assert (
            blob(path.read_bytes())
            == api("qfos-research-v018", "/contents/" + remote + "?ref=" + h)["sha"]
        )
        modules.append(
            dict(
                id="Q23/" + n,
                repo="research",
                branch="research/v023-frontier",
                commit=h,
                path=remote,
                blob=blob(path.read_bytes()),
                sha256=sha(path),
                pr=6,
                status="VERIFIED_REUSABLE",
                domain=desc,
                validation="Q23_VERIFICATION.json",
                scope="frozen offline calculations only, no signal acceptance",
            )
        )
    related = []
    for x in read(I / "extra.json"):
        related.append(
            {k: v for k, v in x.items() if k not in ("branches", "prs", "modules")}
            | dict(
                branch_count=len(x["branches"]),
                pr_count=len(x["prs"]),
                candidate_files=x["modules"][:3],
                status="RESEARCH_REFERENCE",
                usage="metadata only, separate provenance, no import",
            )
        )
    save(
        D / "QFOS_RESEARCH_FRONTIER_INDEX.json",
        dict(
            assets=assets,
            modules=modules,
            related=related,
            contracts=contracts,
            capabilities="QFOS_CROSS_REPOSITORY_CAPABILITY_MATRIX.csv",
            scope="verified means isolated suite at specific pinned SHA. No blanket acceptance. Generic asset result null = not re-audited. Current remote heads in graph override navigation snapshot only.",
        ),
    )
    print(
        len(assets),
        len(modules),
        len(contracts),
        len(related),
        sum(len(x["ancestry"]) for x in graph.values()),
    )


if __name__ == "__main__":
    main()
