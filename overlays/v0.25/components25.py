"""Read-only path and blob metadata. Never check out runtime or research payloads."""

from base25 import sys, W, D, read, check, sha, csv, table
import subprocess as sp

sys.path.insert(0, str(W))
import qfos_memory as qm

Q = D.parent / "v0.23"


def tree(repo, h):
    for p in [
        W / "QFOS_Foundation/proof" / (repo + x + ".git") for x in ("-review", "")
    ] + [Q / "internal/ci.git"]:
        if p.exists():
            t = sp.run(["git", "-C", str(p), "ls-tree", "-rz", h], capture_output=True)
            if t.returncode == 0:
                rows = [x.split("\t", 1) for x in t.stdout.decode().split("\0") if x]
                return {name: meta.split()[-1] for meta, name in rows if qm.safe(name)}
    raise ValueError(h)


def main():
    f = Q / "QFOS_RESEARCH_FRONTIER_INDEX.json"
    check(
        sha(f) == "796d972a80bcff9483a3af9ee85bca1a3c94ce58678672f0ea0577695e748d0d",
        "metadata",
    )
    a = read(f)
    out = []
    with (D / "REF_REVIEW.csv").open(encoding="utf8") as fp:
        live = list(csv.DictReader(fp))
    for r in live:
        if r["original_class"] != "UNIQUE_REUSABLE":
            continue
        check(r["same"] == "True", "recheck")
        t = next(x for x in a["assets"] if x["commit"] == r["live"])
        mapping = tree(t["repo"], r["live"])
        rows = [x for x in a["modules"] if x.get("commit") == r["live"]]
        mode = "SOURCE_PIN"
        if r["branch"].startswith("integration/"):
            mode = "MAPPED_DESTINATION"
            rows = [x for x in a["modules"] if x["repo"] == t["repo"]]
        if not rows:
            mode = "REFERENCE_ONLY"
            target = {
                "93": "profit_v13",
                "94": "profit_v14",
                "122": "qfos3_economic_replay",
                "104": "vse1",
                "106": "vse3",
            }[r["PR"]]
            rows = [
                dict(
                    path=n,
                    blob=b,
                    commit=t["commit"],
                    sha256="",
                    pr=r["PR"],
                    status="NO_UNIT_RECEIPT",
                )
                for n, b in mapping.items()
                if n.endswith(".py")
                and target in n
                and n.startswith(("src/", "tests/"))
            ]
        check(rows, r["PR"])
        for x in rows:
            path = x.get("destination") if mode.startswith("MAPPED") else x["path"]
            if not qm.safe(path) or not qm.safe(x["path"]):
                continue
            candidates = [
                k
                for k, b in mapping.items()
                if b == x["blob"] and k.endswith("/" + x["path"])
            ]
            if mapping.get(path) != x["blob"] and len(candidates) == 1:
                path = candidates[0]
            out.append(
                dict(
                    repo=t["repo"],
                    review_pr=r["PR"],
                    branch=r["branch"],
                    tip=r["live"],
                    target_path=path,
                    tip_blob=mapping.get(path),
                    identical=mapping.get(path) == x["blob"],
                    mode=mode,
                    source_pr=x["pr"],
                    source_commit=x["commit"],
                    source_path=x["path"],
                    source_blob=x["blob"],
                    source_sha256=x["sha256"],
                    prior_status=x["status"],
                    approval=0,
                )
            )
    check(len(set(x["branch"] for x in out)) == 17, "branches")
    table("REUSE_COMPONENTS.csv", out)


if __name__ == "__main__":
    main()
