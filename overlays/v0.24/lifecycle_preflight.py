"""Validate the cumulative Q18..Q23 change using the recovered delta only."""

import hashlib
import io
import json
import re
import subprocess as sp
import zipfile

from lifecycle_recovery import D, F, I, check, git, read, sha, tree

CHECKS = {
    "windows_profile": rb"(?i)[a-z]:[\\/]+Users[\\/]+[A-Za-z0-9_.-]+",
    "unix_profile": rb"(?i)/(?:home|Users)/[a-z0-9_.-]+/",
    "key": rb'(?i)(?:gh[pousr]_[a-z0-9]{24,}|github_pat_\w{15,}|BEGIN [ A-Z]*PRIVATE KEY|AKIA[A-Z0-9]{16}|X-Amz-Signature[=]|https?://[^/\s]+:[^/\s]+@|(?:api_key|password|secret|token)\s*[:=]\s*["\x27][a-z0-9+/=_-]{12,}|Authorization:\s*Bearer\s+[a-z0-9_=+-]{14,})',
    "license_notice": rb"(?i)SPDX-License-Identifier[:]|copyright \(c\)|Creative[ ]Commons",
}


def main():
    state = read(I / "research.json")
    p = I / "research-delta.git"
    base = state["branches"]["main"]["sha"]
    tip = state["prs"]["6"]["head_sha"]
    check(
        base == "789ae30801ad418b672cb60fbb31553d378726b9"
        and tip == "dda5cc8fc950ddccc0c43eb5ae074dcc79db4742",
        "boundary",
    )
    check(
        state["private"]
        and not state["delete_branch_on_merge"]
        and state["allow_merge_commit"],
        "policy",
    )
    check(git(p, "merge-base", base, tip) == base, "ancestry")
    expected = tree(p, tip)
    check(git(p, "merge-tree", "--write-tree", base, tip) == expected, "merge tree")
    target = git(p, "diff", "--name-status", base, tip).splitlines()
    check(len(target) == 218 and all(x.startswith("A\t") for x in target), "preserve")
    check(not git(p, "ls-tree", "-r", tip, ".github/workflows"), "active workflows")

    def listing(h):
        return {
            line.split("\t", 1)[1]: line.split("\t", 1)[0]
            for line in git(p, "ls-tree", "-r", h).splitlines()
        }

    a = listing(base)
    b = listing(tip)
    check(all(b.get(n) == o for n, o in a.items()), "original blob and modes")
    seq = []
    prev = base
    branch = "main"
    for i in range(1, 7):
        pr = state["prs"][str(i)]
        h = pr["head_sha"]
        check(
            pr["base"] == branch and pr["base_sha"] == prev and pr["state"] == "open",
            "PR base",
        )
        check(state["branches"][pr["head"]]["sha"] == h, "head pin")
        check(git(p, "merge-base", prev, h) == prev, "ancestor")
        seq.append(
            {
                "pr": i,
                "head": h,
                "parent_pr_head": prev,
                "tree": tree(p, h),
                "files": len(git(p, "diff", "--name-only", prev, h).splitlines()),
                "draft": pr["draft"],
                "base": branch,
                "branch": pr["head"],
            }
        )
        prev = h
        branch = pr["head"]
    tags = dict(
        zip(
            [
                "research/v0.19",
                "research/v0.20",
                "research/v0.21-review",
                "research/v0.21-foundation-r1",
                "research/v0.22",
                "research/v0.23",
            ],
            [r["head"] for r in seq],
        )
    )
    check(
        not (set(tags) & (set(state["tags"]) | set(state["branches"]))), "name conflict"
    )
    review = [n for n in b if n.startswith("overlays/v0.21/")]
    check(len(review) == 34, "Q21 review only")
    sealed = git(F / "proof/research.git", "rev-parse", "refs/sealed/q21")
    check(
        sealed == "e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c"
        and sealed not in git(p, "rev-list", tip).splitlines(),
        "Q21 separation",
    )
    heads = git(p, "rev-list", "--reverse", base + ".." + tip).splitlines()
    check(len(heads) == 13, "linear chain")
    stream = sp.Popen(
        ["git", "-C", p, "cat-file", "--batch"], stdin=sp.PIPE, stdout=sp.PIPE
    )

    def blob(h, n):
        stream.stdin.write((h + ":" + n + "\n").encode())
        stream.stdin.flush()
        info = stream.stdout.readline().split()
        check(info[1] == b"blob", "file")
        raw = stream.stdout.read(int(info[-1]))
        stream.stdout.read(1)
        return info[0].decode(), raw

    checked = {}
    hits = []
    archives = []

    def inspect(n, data):
        check(b"\x00" not in data and len(data) < 4000000, "non-text")
        for category, pattern in CHECKS.items():
            matches = re.findall(pattern, data)
            if matches:
                hits.append({"path": n, "category": category, "count": len(matches)})

    def guard(n):
        check(
            not re.search(
                r"(?i)(^|[/_.-])r6([/_.-]|$)|hold.?out|credential|\.pem$|(^|/)(raw|internal)/|\.env$",
                n,
            ),
            "path gate",
        )

    for h in heads:
        for line in git(p, "diff", "--name-status", h + "^", h).splitlines():
            op, n = line.split("\t")
            check(op in ("A", "M"), "scope")
            guard(n)
            oid, raw = blob(h, n)
            checked.setdefault(n, []).append(oid)
            if n.endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    check(z.testzip() is None, "crc")
                    for member in z.namelist():
                        guard(member)
                        payload = z.read(member)
                        inspect(n + "/" + member, payload)
                        check(
                            blob(h, n.rsplit("/", 1)[0] + "/" + member)[1] == payload,
                            "nested equality",
                        )
                    archives.append(
                        {
                            "path": n,
                            "sha256": hashlib.sha256(raw).hexdigest(),
                            "matches": len(z.namelist()),
                        }
                    )
            else:
                inspect(n, raw)
    stream.stdin.close()
    check(stream.wait() == 0, "stream")
    check(
        not any(v["category"] == "key" for v in hits),
        "review findings before integration",
    )
    deps = read(F.parent / "QFOS_Foundation_R1/RUNTIME_DEPENDENCY_RESOLUTION.json")
    consumers = {
        k: {
            "boundary_hash": sha(F.parent / "QFOS_Foundation_R1" / d["consumers"]),
            "matching_documents": sum(
                1
                for x in read(F.parent / "QFOS_Foundation_R1" / d["consumers"])[
                    "documents"
                ]
                if any("research" in str(label).lower() for label in x["cross_repo"])
            ),
        }
        for k, d in deps["repositories"].items()
    }
    proof = {
        "original_sha": base,
        "head": tip,
        "head_tree": expected,
        "original_entries": len(a),
        "cumulative_entries": len(b),
        "preserved_mode_and_blob": True,
        "local_merge_tree_matches": True,
        "commits": heads,
        "diff": len(target),
        "intermediate_versions": sum(map(len, checked.values())),
        "historical_edits": {n: v for n, v in checked.items() if len(v) > 1},
        "Q21": {
            "published_review_files": len(review),
            "internal_only": sealed,
            "internal_ancestor": False,
        },
        "pinned_PRs": seq,
        "tag_plan": tags,
        "scan": {
            "zip_readback": archives,
            "hits_without_values": hits,
            "scope": "Changed text including historical versions and both ZIPs. Pattern scan only. No permission to redistribute third-party data; no sealed blob reads.",
        },
        "github": state,
        "private_feature_note": "403 feature unavailable on current private plan for protection, rulesets, effective rules. Branch API protected=false. Verify again before any write.",
        "consumer_sources": consumers,
        "VPS": "UNKNOWN",
        "requested": "one cumulative PR6 merge preserving ancestry, conditional stale PR closure, optional pinned tags. No branch deletion",
        "writes": 0,
    }
    (D / "LIFECYCLE_MAIN_PREFLIGHT.json").write_text(json.dumps(proof, indent=2))
    print(len(a), len(b), len(heads), hits)


if __name__ == "__main__":
    main()
