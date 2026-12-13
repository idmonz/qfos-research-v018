"""Read-only, post-consolidation delta. Preserve the initial 209/108 cohort."""

from lifecycle_recovery import check, read
from lifecycle_remote import D, G, I, cf, datetime, json, request


def observed(k):
    before = read(I / (k + ".json"))
    name = before["repo"]
    heads = {
        r["name"]: r["commit"]["sha"]
        for r in request(name, "/branches?per_page=100", True)
    }
    prs = {
        str(r["number"]): r["head"]["sha"]
        for r in request(name, "/pulls?state=open&per_page=100", True)
    }
    return {
        "branch_count": len(heads),
        "open_count": len(prs),
        "new_heads": {n: h for n, h in heads.items() if n not in before["branches"]},
        "removed_heads": sorted(set(before["branches"]) - set(heads)),
        "changed_heads": {
            n: h
            for n, h in heads.items()
            if n in before["branches"] and h != before["branches"][n]["sha"]
        },
        "new_prs": {n: h for n, h in prs.items() if n not in before["prs"]},
        "no_longer_open": sorted(set(before["prs"]) - set(prs)),
        "open_head_drift": {
            n: h
            for n, h in prs.items()
            if n in before["prs"] and before["prs"][n]["head_sha"] != h
        },
    }


def main():
    with cf.ThreadPoolExecutor(5) as pool:
        delta = dict(zip(G, pool.map(observed, G)))
    merged = read(D / "MAIN_MERGE_RECEIPT.json")
    pre = read(D / "LIFECYCLE_MAIN_PREFLIGHT.json")
    check(
        merged["parents"] == [pre["original_sha"], pre["head"]]
        and merged["tree"] == pre["head_tree"],
        "merge parents and tree",
    )
    check(merged["tags"] == pre["tag_plan"], "tags")
    check(merged["reachable"] == [x["head"] for x in pre["pinned_PRs"]], "reachability")
    check(delta["research"]["changed_heads"]["main"] == merged["merge"], "head drift")
    r = {
        "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "delta": delta,
        "branches": sum(v["branch_count"] for v in delta.values()),
        "open_prs": sum(v["open_count"] for v in delta.values()),
        "originals_reachable": True,
        "original_branches_removed": sum(
            len(v["removed_heads"]) for v in delta.values()
        ),
    }
    (D / "LIFECYCLE_AFTER.json").write_text(json.dumps(r, indent=2))
    print(r["branches"], r["open_prs"], r["original_branches_removed"])


if __name__ == "__main__":
    main()
