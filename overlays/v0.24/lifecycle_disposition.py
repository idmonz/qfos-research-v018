"""Branch and PR decisions at the locked Q23 handoff. Does not mutate Git refs."""

import collections
import csv
import hashlib
import re

from lifecycle_recovery import D, F, I, Q, check, git, read
from lifecycle_remote import G


def reachable(node, parents):
    stack = [node]
    seen = set()
    while stack:
        x = stack.pop()
        if x not in seen:
            seen.add(x)
            check(x in parents, "incomplete ancestry " + x)
            stack.extend(parents[x])
    return seen


def pick(paths):
    safe = [
        n
        for n in paths
        if not re.search(
            r"(?i)(?:^|[/_.-])r6(?:[/_.-]|$)|hold.?out|secret|private|token|\.env|credential|key|sealed|/raw/|/data/|^[=+@-]",
            n,
        )
        and n.isascii()
    ]

    def score(n):
        if (
            n.endswith((".py", ".js", ".ts", ".mjs", ".sh"))
            and "test" not in n
            and "init__" not in n
        ):
            return 0
        if n.startswith(".github/workflows/"):
            return 1
        if n.endswith(".md") and not n.endswith(("README.md", "AGENTS.md")):
            return 2
        if n.endswith((".py", ".js", ".md", ".ps1")):
            return 3
        return 4

    return sorted(safe, key=lambda n: (score(n), len(n)))[:2]


def main():
    prior = {
        (a["repository"], a["branch"]): a
        for a in read(F / "BRANCH_DISPOSITION.json")
        if a["scope"] == "remote"
    }
    idx = read(Q / "QFOS_RESEARCH_FRONTIER_INDEX.json")
    front = {
        (a["repo"], a["branch"]): a
        for a in idx["assets"]
        if a["scope"].startswith("remote")
    }
    modules = collections.defaultdict(list)
    for a in idx["modules"]:
        modules[(a["repo"], a["commit"])].append(a["path"])
    with (Q / "QFOS_CROSS_REPOSITORY_CAPABILITY_MATRIX.csv").open(
        encoding="utf-8-sig"
    ) as f:
        observed = {
            (x["저장소"], x["commit"]): [x["계열"], x["해결"], x["한계"], x["상태"]]
            for x in csv.DictReader(f)
        }
    recover = read(D / "LIFECYCLE_RECOVERY.json")
    rows = []
    batch = {}
    observations = {}
    for k, old in G.items():
        state = read(I / (k + ".json"))
        repo = state["repo"]
        rr = recover[k]
        parents = dict(old["ancestry"])
        default = state["default_branch"]
        top = state["branches"][default]["sha"]
        check(set(state["branches"]) == set(old["branches"]), k + " branch drift")
        check(
            set(state["prs"])
            == {n for n, v in old["pr"].items() if v["state"] == "open"},
            k + " PR drift",
        )
        db = F / "proof" / (k + ".git")
        delta = I / (k + "-delta.git")
        current = reachable(top, parents)
        for n, v in state["branches"].items():
            check(
                v["sha"] == old["branches"][n]
                or k == "research"
                and n == "research/v023-frontier"
                and v["sha"] == "dda5cc8fc950ddccc0c43eb5ae074dcc79db4742",
                "unexpected drift",
            )
            if v["sha"] not in parents:
                parents[v["sha"]] = git(
                    delta, "show", "-s", "--format=%P", v["sha"]
                ).split()
        for i, x in state["prs"].items():
            check(
                x["source_repo"] == "idmonz/" + repo
                and x["head_sha"] == state["branches"][x["head"]]["sha"]
                and x["base"] in state["branches"],
                "PR identity",
            )
        leaves = {}
        for i, x in state["prs"].items():
            leaves[i] = reachable(x["head_sha"], parents)
        collected = []
        for n, v in state["branches"].items():
            h = v["sha"]
            a = front.get((k, n), {})
            b = prior.get((repo, n), {})
            basis = b.get("disposition", "DELTA")
            ps = [i for i, x in state["prs"].items() if x["head"] == n]
            children = [i for i, x in state["prs"].items() if x["base"] == n]
            prs = [i for i, x in old["pr"].items() if x["head"] == n]
            merged = [
                i
                for i in prs
                if old["pr"][i]["merged"] and old["pr"][i]["head_sha"] == h
            ]
            upstream = [i for i, seen in leaves.items() if h in seen and i not in ps]
            closures = reachable(h, parents)
            protected = (
                v["protected"]
                or a.get("status") == "PROTECTED"
                or basis == "KEEP_PROTECTED"
                or k == "evidence"
            )
            source = modules[(k, h)]
            paths = []
            classif = "UNKNOWN"
            economic = observed.get((k, h))
            result = " / ".join(economic) if economic else "UNKNOWN"
            pinned = n.startswith("integration/")
            why = "NO VERIFIED SUCCESSOR"
            action = "HOLD FOR OWNER AND EVIDENCE REVIEW"
            if h in rr.get("recovered_trees", {}):
                obj = delta
                restore = f"{k}-post-foundation.bundle"
                ref = rr["delta_ref"]
                prefix = "overlays/v0.24/internal/lifecycle/"
            elif h == rr.get("review_commit"):
                obj = F / "proof" / (k + "-review.git")
                restore = k + ".review.bundle"
                ref = "refs/heads/" + n
                prefix = "QFOS_Foundation/vault/"
            else:
                obj = db
                restore = k + ".bundle"
                ref = "refs/snapshot/heads/" + n
                prefix = "QFOS_Foundation/vault/"
                check(
                    read(F / "review" / (k + "_restore.json"))["refs"].get(ref) == h,
                    "archive ref",
                )
            addon = restore.endswith("post-foundation.bundle")
            if n.startswith("evidence/"):
                protected = True
            if protected:
                classif = "PROTECTED"
                why = "SEALED OR APPEND-ONLY BOUNDARY"
                action = "KEEP IMMUTABLE"
                result = "METADATA ONLY"
            elif n == default:
                classif = "RUNTIME_REQUIRED" if k != "research" else "ACTIVE_RESEARCH"
                why = "DEFAULT REFERENCE"
                action = "KEEP DEFAULT"
            elif basis == "KEEP_RUNTIME":
                classif = "RUNTIME_REQUIRED"
                why = "PRIOR PIN OR RUNTIME ROUTING; CURRENT VPS UNKNOWN"
                action = "KEEP FOR OPERATIONS"
            elif k == "research":
                i = ps[0]
                classif = "ACTIVE_RESEARCH"
                why = "Q18-Q23 CUMULATIVE HISTORY"
                action = (
                    "CUMULATIVE MERGE REVIEW PR6"
                    if i == "6"
                    else "CONDITIONAL CLOSE AFTER PR6 REACHABILITY"
                )
                result = {
                    "1": "Q19 C13 bridge; no alpha authority",
                    "2": "Q20 Holm 0/665 positive",
                    "3": "Q21 review only; internal original excluded",
                    "4": "R1 fixture only",
                    "5": "Q22 0/5 accepted",
                    "6": "Q23 0/8 accepted",
                }[i]
            elif h in current:
                classif = "MERGED_REACHABLE"
                why = "EXACT SHA REACHABLE FROM DEFAULT"
                action = (
                    "CLEANUP REVIEW AFTER CONSUMER AND REF CHECKS"
                    if basis == "ARCHIVE_REVIEW_ONLY"
                    and not ps
                    and not children
                    and not b.get("releases")
                    else "KEEP UNTIL DEPENDENCY REVIEW"
                )
            elif source or pinned:
                classif = "UNIQUE_REUSABLE"
                why = "PINNED FOUNDATION MODULES" if source else "INTEGRATION CANDIDATE"
                action = "SELECT COMPONENTS AND TEST; KEEP SHA"
            elif economic and economic[3] == "REJECTED_IMPLEMENTATION":
                classif = "REJECTED_RESEARCH"
                why = "NEGATIVE RESULT; NO CODE VERDICT"
                action = (
                    "CONDITIONAL PR RETIREMENT REVIEW; KEEP EVIDENCE"
                    if not children
                    else "PRESERVE STACK UNTIL CHILD RESOLVED"
                )
            elif k == "quant" and "122" in ps and "123" in upstream:
                classif = "UNIQUE_REUSABLE"
                why = "RUFF PIN CARRIED TO PR124; PR123 ANCESTRY"
                action = "KEEP CI FIX AND STACK"
            elif economic and economic[3] == "SOURCE_BLOCKED":
                why = "MISSING SOURCE OR TIMING EVIDENCE"
            elif k == "quant" and set(ps) & {"93", "94", "104", "106"}:
                classif = "UNIQUE_REUSABLE"
                why = "VERSIONED RESEARCH OR CONTROL IMPLEMENTATION"
                action = "ISOLATE CONTROL AND REVIEW BEFORE INTEGRATION"
            if not protected:
                if n == default:
                    paths = pick(a.get("paths", {}))
                else:
                    link = (
                        (b.get("vs_default", {}).get("merge_bases") or [None])[0]
                        if b
                        else git(obj, "merge-base", top, h)
                    )
                    start = link if link != h else parents[h][0] if parents[h] else None
                    if start:
                        paths = pick(
                            git(
                                obj, "diff", "--name-only", "--no-renames", start, h
                            ).splitlines()
                        )
                    if not paths:
                        paths = pick(a.get("paths", {}))
            path_sample = " | ".join(paths)
            domain = "PROTECTED METADATA" if protected else a.get("domain", "delta")
            feature = (
                domain
                + " | "
                + (
                    path_sample
                    or ("DEFAULT" if n == default else "NO SAFE REPRESENTATIVE PATH")
                )
            )
            if source:
                feature += " | " + str(len(source)) + " foundational file references"
            if pinned:
                feature += (
                    " | "
                    + str(len([r for r in idx["modules"] if r["repo"] == k]))
                    + " indexed components"
                )
            if k == "research" and n != default:
                feature = state["prs"][ps[0]]["head"] + " | " + path_sample
            if protected:
                runtime = "PROTECTED"
            elif classif == "RUNTIME_REQUIRED":
                runtime = "RETAIN PRIOR PIN OR DEFAULT; VPS UNKNOWN"
            elif k == "research":
                runtime = "NO HOSTED WORKFLOW; VPS UNKNOWN"
            else:
                runtime = "UNKNOWN"
            exacttree = old["trees"].get(h) or rr.get("recovered_trees", {}).get(h)
            check(exacttree is not None, "tree")
            branchrow = {
                "kind": "BRANCH",
                "repository": "idmonz/" + repo,
                "head": n,
                "sha": h,
                "tree": exacttree,
                "default_sha": top,
                "reachable_from_default": int(h in current),
                "ahead": len(closures - current),
                "behind": len(current - closures),
                "prior_decision": basis,
                "classification": classif,
                "reason": why,
                "feature_or_file_sample": feature,
                "economic_result": result,
                "pr": " ".join(ps) or " ".join(prs),
                "pr_state": "OPEN"
                if ps
                else "MERGED"
                if merged
                else "CLOSED_OR_HISTORICAL"
                if prs
                else "NONE",
                "merged_at_exact_sha": " ".join(merged),
                "draft": "",
                "base_ref": "",
                "base_sha": "",
                "current_base_sha": "",
                "base_drift": "",
                "dependent_open_pr": " ".join(children),
                "contained_by_open_pr": " ".join(upstream),
                "operation": runtime,
                "archive": prefix + restore,
                "archive_ref": ref,
                "requires_base": rr.get("base") if addon else "",
                "archive_sha256": rr["delta_sha256"]
                if addon
                else rr["review_bundle"]
                if ".review." in restore
                else rr["original_bundle"],
                "recovery": "VERIFIED",
                "recommendation": action,
                "authorized_now": "NO",
                "github_checked": state["checked"],
            }
            rows.append(branchrow)
            for i in ps:
                pr = state["prs"][i]
                rows.append(
                    branchrow
                    | {
                        "kind": "PR",
                        "pr": i,
                        "pr_state": "OPEN",
                        "draft": int(pr["draft"]),
                        "base_ref": pr["base"],
                        "base_sha": pr["base_sha"],
                        "current_base_sha": state["branches"][pr["base"]]["sha"],
                        "base_drift": int(
                            pr["base_sha"] != state["branches"][pr["base"]]["sha"]
                        ),
                        "merged_at_exact_sha": "",
                    }
                )
            if action.startswith("CLEANUP REVIEW"):
                collected.append(n)
        observations[k] = {
            "repo": repo,
            "checked": state["checked"],
            "private": state["private"],
            "workflow_count": state["workflow_count"],
            "rulesets": state["rulesets"],
            "branch_count": len(state["branches"]),
            "open_count": len(state["prs"]),
            "default": default,
            "prior_cleanup_review": collected,
            "default_sha": top,
            "unchanged_since_Q23_except_final_SHA": True,
        }
    for kind, size in [("BRANCH", 209), ("PR", 108)]:
        group = [r for r in rows if r["kind"] == kind]
        check(len(group) == size, kind)
        check(
            len(
                {
                    (r["repository"], r["head"] if kind == "BRANCH" else r["pr"])
                    for r in group
                }
            )
            == size,
            "unique",
        )
        batch[kind] = collections.Counter(r["classification"] for r in group)
    primary = D / "BRANCH_PR_DISPOSITION.csv"
    with primary.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    import json

    report = {
        "repositories": observations,
        "totals": batch,
        "sha256": hashlib.sha256(primary.read_bytes()).hexdigest(),
        "boundary": "209 remote heads and 108 open PRs before PR7; includes final PR6 head; no writes",
        "eligible_now": 0,
    }
    (D / "LIFECYCLE_SNAPSHOT.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    print(batch, flush=True)


if __name__ == "__main__":
    main()
