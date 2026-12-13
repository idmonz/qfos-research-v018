from pathlib import Path
import sys

from refresh import *


def one(name):
    q = api(name, "")
    branch = q["default_branch"]
    tr = api(name, "/git/trees/" + branch + "?recursive=1")
    items = [
        x
        for x in tr["tree"]
        if x["type"] == "blob"
        and not re.search(
            r"(?i)secret|credential|hold.?out|protected|sealed|(^|[/_.-])r6([/_.-]|$)",
            x["path"],
        )
    ]
    br = {x["name"]: x["commit"]["sha"] for x in rows(name, "/branches")}
    prs = [
        [
            a["number"],
            a["state"],
            a["merged_at"] is not None,
            a["draft"],
            a["head"]["sha"],
            a["base"]["sha"],
        ]
        for a in rows(name, "/pulls?state=all")
    ]
    commit = api(name, "/git/commits/" + br[branch])
    r = dict(
        repo=name,
        branch=branch,
        sha=br[branch],
        tree=tr["sha"],
        parents=[x["sha"] for x in commit["parents"]],
        branches=br,
        prs=prs,
        tags=len(rows(name, "/tags")),
        releases=len(rows(name, "/releases")),
        agents=[x["sha"] for x in items if x["path"] == "AGENTS.md"],
        modules=[
            (x["path"], x["sha"])
            for x in items
            if re.search(
                "(?i)alpha|quant|portfolio|pine|factor|qfos|backtest|execution|strategy|readme",
                x["path"],
            )
            and x["path"].lower().endswith((".py", ".pine", ".md", ".ts"))
        ][:12],
    )
    return r


with cf.ThreadPoolExecutor(3) as pool:
    r = list(
        pool.map(
            one,
            [
                "quant-product-foundry",
                "Global-Terminal",
                "multi-factor-model",
                "ICT-MODEL-TV-indicator-",
                "ORB",
                "ahft",
                "ict",
                "sentinel-plus",
            ],
        )
    )
    save(I / "extra.json", r)
    print([(x["repo"], len(x["branches"]), len(x["prs"])) for x in r])
