"""Read-only GitHub metadata refresh. Keep full snapshots under the local private directory."""

from pathlib import Path
import json, sys, datetime, subprocess as sp, hashlib, concurrent.futures as cf, re

D = Path(__file__).resolve().parent
W = D.parents[1]
F = W / "QFOS_Foundation"
I = D / "internal"
sys.path.insert(0, str(F / "tools"))
import common as old


def read(p):
    return json.loads(Path(p).read_bytes())


def save(p, x):
    Path(p).write_bytes(
        json.dumps(
            x, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
        + b"\n"
    )


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def command(*args):
    return sp.check_output(args, stderr=sp.PIPE).decode().strip()


def api(repo, path, paginate=False):
    args = ["gh", "api", "repos/idmonz/" + repo + path]
    return json.loads(command(*args, *(["--paginate", "--slurp"] if paginate else [])))


def rows(repo, path):
    return [
        x
        for page in api(
            repo, path + ("&" if "?" in path else "?") + "per_page=100", True
        )
        for x in page
    ]


def history(k, repo):
    def src(s):
        return old.load("census/extras/" + k + ".json")[s]

    meta = old.data(k)
    live = command("git", "ls-remote", "--heads", "--tags", old.remote(k))
    branches = {}
    tags = {}
    for l in live.splitlines():
        h, n = l.split()
        (branches if "/heads/" in n else tags)[n.split("/", 2)[-1]] = h
    pulls = {}
    for x in rows(repo, "/pulls?state=all"):
        pulls[str(x["number"])] = dict(
            head=x["head"]["ref"],
            base=x["base"]["ref"],
            head_sha=x["head"]["sha"],
            base_sha=x["base"]["sha"],
            state=x["state"],
            draft=x["draft"],
            merged=x["merged_at"] is not None,
            merge_sha=x["merge_commit_sha"],
        )
    releases = [
        dict(
            tag=x["tag_name"],
            target=x["target_commitish"],
            assets=[[a["id"], a.get("digest")] for a in x["assets"]],
        )
        for x in rows(repo, "/releases")
    ]
    runs = {v["id"]: v for v in src("workflow_runs")}
    for page in range(1, 11):
        r = api(repo, f"/actions/runs?per_page=100&page={page}")["workflow_runs"]
        stop = any(x["id"] in runs for x in r)
        for x in r:
            runs[x["id"]] = {
                a: x[a]
                for a in [
                    "id",
                    "head_sha",
                    "head_branch",
                    "path",
                    "conclusion",
                    "event",
                    "html_url",
                    "status",
                ]
            }
        if stop or len(r) < 100:
            break
    local = {}
    for num, p in enumerate(old.orig[k]):
        if (p / ".git").exists():
            for l in command(
                "git",
                "-C",
                str(p),
                "for-each-ref",
                "--format=%(objectname) %(refname)",
                "refs/heads",
                "refs/sealed",
            ).splitlines():
                h, n = l.split(" ", 1)
                local[str(num) + "/" + n] = h
    prev = {x["name"]: x["sha"] for x in meta["branches"]}
    restore = old.load("review/" + k + "_restore.json")
    parents = old.load("review/" + k + "_commits.json")["parents"]
    changes = {}
    for n, h in branches.items():
        if prev.get(n) != h or h not in parents:
            c = api(repo, "/git/commits/" + h)
            changes[n] = dict(
                tree=c["tree"]["sha"],
                parents=[t["sha"] for t in c["parents"]],
                before=prev.get(n),
                after=h,
            )
            parents[h] = changes[n]["parents"]
        else:
            pass
    return dict(
        repo=repo,
        branches=branches,
        prs=pulls,
        local=local,
        ci=list(runs.values()),
        tags=tags,
        releases=releases,
        parents=parents,
        delta_from_foundation=changes,
        removed_since_foundation=sorted(set(prev) - set(branches)),
        bundle_sha256=restore["sha256"],
        archived_refs=restore["refs"],
        artifacts=len(src("artifacts")),
    )


def related(name):
    info = api(name, "")
    branch = info["default_branch"]
    tree = api(name, "/git/trees/" + branch + "?recursive=1")
    safe = [
        x
        for x in tree["tree"]
        if not re.search(
            r"(?i)secret|credential|hold.?out|protected|sealed|(^|[/_.-])r6([/_.-]|$)",
            x["path"],
        )
    ]
    terms = [
        "qfos",
        "alpha",
        "pine",
        "fund",
        "quant",
        "portfolio",
        "backtest",
        "factor",
        "crypto",
        "trader",
        "binance",
    ]
    hits = {t: sum(t in x["path"].lower() for x in safe) for t in terms}
    return dict(
        repo=name,
        tree=tree["sha"],
        branch=branch,
        hits=hits,
        total=len(safe),
        truncated=tree["truncated"],
        private=info["private"],
        samples=[
            x["path"]
            for x in safe
            if x["path"].lower().endswith((".py", ".pine", ".md"))
        ][:8],
    )


def main():
    I.mkdir(exist_ok=True)
    out = {}
    others = {}
    with cf.ThreadPoolExecutor(4) as pool:
        for k, x in zip(old.repos, pool.map(history, old.repos, old.repos.values())):
            out[k] = x
            print(
                k,
                len(x["branches"]),
                len(x["prs"]),
                len(x["ci"]),
                len(x["local"]),
                flush=True,
            )
        allnames = json.loads(
            command("gh", "repo", "list", "idmonz", "--limit", "200", "--json", "name")
        )
        for x in pool.map(
            related,
            [v["name"] for v in allnames if v["name"] not in old.repos.values()],
        ):
            others[x["repo"]] = x
    p = I / "graph.json"
    if p.exists():
        prev = read(p)["core"]
        delta = {
            k: {
                n: [prev[k]["branches"].get(n), x["branches"].get(n)]
                for n in set(prev[k]["branches"]) | set(x["branches"])
                if prev[k]["branches"].get(n) != x["branches"].get(n)
            }
            for k, x in out.items()
        }
        save(I / ("delta_" + sha(p)[:14] + ".json"), delta)
        print("changed refs", sum(map(len, delta.values())))
        p.rename(I / ("graph_" + sha(p) + ".json"))
    save(
        p,
        dict(
            time=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            core=out,
            related=others,
        ),
    )


if __name__ == "__main__":
    main()
