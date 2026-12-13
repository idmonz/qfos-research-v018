"""Eligibility review only. Do not mutate any ref."""

from base25 import sys, W, V, I, read, csv, check, emit, table
from collections import Counter
import subprocess as sp
import concurrent.futures as cf

sys.path.insert(0, str(W))
import qfos_memory


def live(name):
    prefix = "https://github.com/idmonz/" + name + ".git"
    data = sp.check_output(
        ["git", "ls-remote", "--symref", prefix, "HEAD", "refs/heads/*"], timeout=60
    ).decode()
    default = data.splitlines()[0].split()[1].removeprefix("refs/heads/")
    return default, {
        k[11:]: v
        for v, k in (row.split() for row in data.splitlines()[1:])
        if k.startswith("refs/heads/")
    }


def main():
    q = qfos_memory.Lookup()
    maps = {v["repo"]: k for k, v in q.index["repos"].items()}
    with cf.ThreadPoolExecutor(4) as pool:
        current = dict(zip(maps, pool.map(live, maps)))
    reviews = []
    with (V / "BRANCH_PR_DISPOSITION.csv").open(encoding="utf-8-sig") as f:
        for x in csv.DictReader(f):
            if x["kind"] != "BRANCH" or x["classification"] not in (
                "MERGED_REACHABLE",
                "UNIQUE_REUSABLE",
            ):
                continue
            repo = x["repository"].split("/")[1]
            key = maps[repo]
            branch = x["head"]
            default, refs = current[repo]
            same = refs.get(branch) == x["sha"]
            unchanged = refs[default] == x["default_sha"]
            prs = q.index["repos"][key]["pr"]
            active = [
                n
                for n, v in prs.items()
                if v["state"] == "open" and branch in [v["base"], v["head"]]
            ]
            local = "NOT_AVAILABLE"
            if same and unchanged:
                for suffix in ("-review", "", "-ci"):
                    p = W / "QFOS_Foundation/proof" / (key + suffix + ".git")
                    if key == "quant" and suffix == "-ci":
                        p = V.parent / "v0.23/internal/ci.git"
                    if not p.exists():
                        continue
                    test = sp.run(
                        [
                            "git",
                            "-C",
                            str(p),
                            "merge-base",
                            "--is-ancestor",
                            x["sha"],
                            refs[default],
                        ],
                        capture_output=True,
                    )
                    if test.returncode in [0, 1]:
                        local = "REACHABLE" if not test.returncode else "NOT_REACHABLE"
                        break
            reuse = x["classification"] == "UNIQUE_REUSABLE"
            reviews.append(
                dict(
                    repository=x["repository"],
                    branch=branch,
                    original=x["sha"],
                    live=refs.get(branch),
                    default=default,
                    base_sha=refs[default],
                    same=same,
                    base_unchanged=unchanged,
                    local_ancestry=local,
                    PR=x["pr"],
                    related_open_pr=",".join(active),
                    original_class=x["classification"],
                    scope=x["feature_or_file_sample"],
                    result=x["economic_result"],
                    dependency=x["operation"],
                    restore=x["archive_ref"],
                    recovery_sha256=x["archive_sha256"],
                    recommendation="REVIEW_COMPONENTS_ONLY"
                    if reuse
                    else "HOLD_DRIFT"
                    if not same or not unchanged
                    else "HOLD_PR"
                    if active
                    else "RECHECK_RUNTIME_OWNER_THEN_SEEK_APPROVAL",
                    authorized_changes=0,
                )
            )
    check(len(reviews) == 50, "eligibility")
    table("REF_REVIEW.csv", reviews)
    evidence = read(I / "search.json")
    sources = {}
    for k, r in evidence.items():
        sources[k] = {
            "pinned": [
                {
                    i: x.get(i)
                    for i in [
                        "repo",
                        "pr",
                        "commit",
                        "path",
                        "blob",
                        "sha256",
                        "status",
                    ]
                }
                for x in r["frontier"]
            ],
            "failures": [x["id"] for x in r["failure"]],
        }
    summary = {
        k: dict(
            repo=v["repo"],
            remote_heads=len(current[v["repo"]][1]),
            safe_open=sum(x["state"] == "open" for x in v["pr"].values()),
        )
        for k, v in q.index["repos"].items()
    }
    emit(
        "MEMORY_REVIEW.json",
        dict(
            sources=sources,
            repositories=summary,
            as_of=q.index["time"],
            classifications=Counter(x["original_class"] for x in reviews),
            actions=Counter(x["recommendation"] for x in reviews),
            exclusions="All other branches including UNKNOWN and operations are out of scope. Open PR counts reflect only memory-visible metadata. External service references not attested.",
        ),
    )
    print(
        Counter(x["local_ancestry"] for x in reviews),
        Counter(x["recommendation"] for x in reviews),
    )


if __name__ == "__main__":
    main()
