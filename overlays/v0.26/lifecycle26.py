"""Read-only inventory. Use approved restoration proofs for unchanged parent SHAs."""

from common26 import I, U, D, W, check, read, table, sys, csv
import subprocess as sp, concurrent.futures as cf, json

sys.path.insert(0, str(W))
F = W / "QFOS_Foundation"


def cmd(*args):
    return sp.check_output(args, encoding="utf8")


def get(repo):
    def items(key):
        return sum(
            json.loads(
                cmd("gh", "api", "--paginate", "--slurp", f"repos/idmonz/{repo}/{key}")
            ),
            [],
        )

    return {x["name"]: x for x in items("branches?per_page=100")}, items(
        "pulls?state=open&per_page=100"
    )


def main():
    refs = read(D / "PR8.json")["refs"]
    deps = read(F / "RUNTIME_DEPENDENCY_MATRIX.json")
    repo = {
        v["repo"]: k
        for k, v in read(U / "MEMORY_REVIEW.json")["repositories"].items()
        if k != "evidence"
    }
    with cf.ThreadPoolExecutor(4) as pool:
        online = dict(zip(repo, pool.map(get, repo)))
    records = []
    for x in csv.DictReader((U / "REF_REVIEW.csv").open()):
        if x["original_class"] == "MERGED_REACHABLE":
            records.append(
                (
                    x["repository"].split("/")[1],
                    x["branch"],
                    x["live"],
                    x["base_sha"],
                    x["recovery_sha256"],
                )
            )
    for k, v in refs.items():
        if k.startswith("refs/heads/research/") and "v025" not in k:
            records.append(
                ("qfos-research-v018", k[11:], v, refs["refs/heads/main"], None)
            )
    task = read(I / "win.json")
    reviews = []
    for name, branch, prior, main, backup in records:
        branches, prs = online[name]
        k = repo[name]
        r = branches[branch]
        h = r["commit"]["sha"]
        check(h == prior and branches["main"]["commit"]["sha"] == main, "drift")
        dep = deps[name]
        if k == "research":
            tags = [n for n, v in refs.items() if n.startswith("refs/tags/") and v == h]
            check(tags, "tag")
            proof = "pinned " + tags[0]
            db = U / "internal/q25.git"
        else:
            db = F / "proof" / (k + ".git")
            proof = "Q25 verified unchanged reachable"
            check(read(F / "review" / (k + "_restore.json"))["verified"], "restore")
        # Export the commit and tree identity from restored storage, no blob access.
        tree = cmd("git", "-C", str(db), "rev-parse", h + "^{tree}").strip()
        cmd("git", "-C", str(db), "cat-file", "-e", tree)
        linked = [
            p["number"] for p in prs if branch in [p["base"]["ref"], p["head"]["ref"]]
        ]
        reviews.append(
            dict(
                repo=name,
                branch=branch,
                sha=h,
                main=main,
                tree=tree,
                proof=proof,
                backup=backup or "tag+main",
                open_dependencies=str(linked),
                branch_protected=r["protected"],
                protection_detail="UNKNOWN",
                possible_prior_consumer=branch in dep["possible_consumers"],
                local_scheduler=task.get(branch, "UNKNOWN"),
                VPS="UNKNOWN",
                external_services="UNKNOWN",
                approval=0,
                decision="KEEP",
            )
        )
    check(len(reviews) == 40, "scope")
    table("LIFECYCLE.csv", reviews)
    print(len(reviews), sum(x["branch_protected"] for x in reviews))


if __name__ == "__main__":
    main()
