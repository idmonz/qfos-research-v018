"""Read-only inventory; metadata requests only. Do not persist webhook URLs or auth configuration."""

import concurrent.futures as cf
import datetime
import functools
import json
import operator
import re
import subprocess as sp
from pathlib import Path

D = Path(__file__).resolve().parent
I = D / "internal/lifecycle"
I.mkdir(parents=True, exist_ok=True)
G = json.loads((D.parent / "v0.23/GIT_RESEARCH_GRAPH.json").read_bytes())["core"]


def request(repo, route="", pages=False):
    a = ["gh", "api", "--method", "GET", "repos/idmonz/" + repo + route]
    if pages:
        a += ["--paginate", "--slurp"]
    p = sp.run(a, capture_output=True, check=False)
    if p.returncode:
        m = re.search(rb"HTTP (\d+)", p.stderr)
        return {"http_error": m[1].decode() if m else "UNKNOWN"}
    v = json.loads(p.stdout)
    return functools.reduce(operator.iadd, v, []) if pages else v


def run(k):
    if (I / (k + ".json")).exists():
        raise FileExistsError("Use a fresh snapshot directory")
    name = G[k]["repo"]

    def get(*a):
        return request(name, *a)

    p = get()
    r = {
        "repo": name,
        "checked": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    r.update(
        {
            x: p.get(x)
            for x in [
                "private",
                "default_branch",
                "archived",
                "allow_merge_commit",
                "allow_squash_merge",
                "allow_rebase_merge",
                "delete_branch_on_merge",
                "allow_auto_merge",
                "has_pages",
            ]
        }
    )
    branches = get("/branches?per_page=100", True)
    assert isinstance(branches, list), branches
    r["branches"] = {
        b["name"]: {"sha": b["commit"]["sha"], "protected": b["protected"]}
        for b in branches
    }
    prs = get("/pulls?state=open&per_page=100", True)
    assert isinstance(prs, list), prs
    r["prs"] = {
        str(p["number"]): {
            "base": p["base"]["ref"],
            "head": p["head"]["ref"],
            "base_sha": p["base"]["sha"],
            "head_sha": p["head"]["sha"],
            "draft": p["draft"],
            "state": p["state"],
            "merged": bool(p["merged_at"]),
            "source_repo": (p["head"]["repo"] or {}).get("full_name"),
        }
        for p in prs
    }
    rules = get("/rulesets?includes_parents=true&per_page=100", True)
    r["rulesets"] = (
        [
            {"id": x["id"], "target": x["target"], "enforcement": x["enforcement"]}
            for x in rules
        ]
        if isinstance(rules, list)
        else rules
    )
    flows = get("/actions/workflows?per_page=100")
    r["workflow_count"] = flows.get("total_count", flows.get("http_error"))
    r["workflow_files"] = [
        x["path"] for x in flows.get("workflows", []) if x["state"] == "active"
    ]
    if k == "research":
        for key, path in [
            ("protection", "/branches/main/protection"),
            ("effective_rules", "/rules/branches/main"),
            ("deployments", "/deployments?per_page=100"),
            ("environments", "/environments"),
            ("hooks", "/hooks?per_page=100"),
            ("tags", "/tags?per_page=100"),
            ("release", "/releases?per_page=100"),
            ("pages", "/pages"),
        ]:
            x = get(path)
            if isinstance(x, dict) and "http_error" in x:
                r[key] = x
                continue
            if key == "hooks":
                r[key] = [{"active": j["active"], "events": j["events"]} for j in x]
            elif key == "protection":
                r[key] = sorted(x.keys())
            elif key == "effective_rules":
                r[key] = [j["type"] for j in x]
            elif key == "tags":
                r[key] = {j["name"]: j["commit"]["sha"] for j in x}
            elif key == "release":
                r[key] = [j["tag_name"] for j in x]
            elif key == "environments":
                r[key] = x["total_count"]
            elif key == "pages":
                r[key] = x.get("source", {}).get("branch", "unknown")
            else:
                r[key] = len(x)
        r["pr_detail"] = {}
        for i in range(1, 7):
            x = get("/pulls/" + str(i))
            assert x["head"]["sha"] == r["prs"][str(i)]["head_sha"]
            r["pr_detail"][str(i)] = {
                a: x.get(a)
                for a in [
                    "mergeable",
                    "mergeable_state",
                    "merged",
                    "draft",
                    "state",
                    "changed_files",
                    "additions",
                    "deletions",
                ]
            }
        comp = get(
            "/compare/"
            + r["branches"]["main"]["sha"]
            + "..."
            + r["prs"]["6"]["head_sha"]
        )
        r["compare"] = {
            "ahead": comp["ahead_by"],
            "behind": comp["behind_by"],
            "count": comp["total_commits"],
            "files_by_status": {
                s: sum(j["status"] == s for j in comp["files"])
                for s in {j["status"] for j in comp["files"]}
            },
        }
    (I / (k + ".json")).write_text(json.dumps(r, indent=2))
    print(k, len(r["branches"]), len(r["prs"]), flush=True)


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(5) as pool:
        list(pool.map(run, G))
