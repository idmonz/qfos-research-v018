"""Read-only Q24.1 acceptance and bounded recovery drill. Never changes remote refs."""

import subprocess as sp, sys, hashlib, json, zipfile, io, datetime, concurrent.futures
from pathlib import Path

D = Path(__file__).resolve().parent
W = D.parents[1]
S = D.parent / "v0.24.1"
V = D.parent / "v0.24"
I = D / "internal"
p = V / "internal/q24.git"
sys.path.insert(0, str(V / "internal"))
from ship24 import scan, git, mt

repo = "idmonz/qfos-research-v018"
url = "https://github.com/" + repo + ".git"
tip = "476ee632c26c3874907ba8dc324733caa2d26d9a"
base = "1d4637188517f76a8bbe99d76d88a3ef153ffb3d"
tag24 = "85dc24dc13c1380ee719bc2efb2306517e4ff5e5"


def read(x):
    return json.loads(Path(x).read_bytes())


def check(x, msg):
    if not x:
        raise ValueError(msg)


def api(s):
    r = sp.run(["gh", "api", "repos/" + repo + s], capture_output=True, timeout=40)
    if r.returncode:
        if b"403" in r.stderr:
            return "403"
        if b"404" in r.stderr:
            return "404"
        raise ValueError(s)
    return json.loads(r.stdout)


def g(*a):
    return git(p, *a).decode().strip()


def main():
    endpoints = [
        "",
        "/branches/main",
        "/pulls/7",
        "/actions/workflows",
        "/hooks",
        "/deployments",
        "/rulesets",
        "/branches/main/protection",
        "/rules/branches/main",
        "/commits/" + tip + "/check-runs",
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        info, maininfo, pr, w, h, d, r, b, rules, ci = list(ex.map(api, endpoints))
    check(
        info["private"]
        and info["allow_merge_commit"]
        and not info["delete_branch_on_merge"],
        "settings",
    )
    check(
        maininfo["commit"]["sha"] == base
        and pr["head"]["sha"] == tip
        and pr["base"]["ref"] == "research/v023-frontier"
        and pr["state"] == "open"
        and pr["draft"],
        "drift",
    )
    check(not w["total_count"] and not h and not d, "triggers")
    refs = {
        n: v
        for v, n in (
            x.split()
            for x in g("ls-remote", url, "refs/heads/*", "refs/tags/*").splitlines()
        )
    }
    old = read(V / "MAIN_MERGE_RECEIPT.json")["tags"]
    check(all(refs["refs/tags/" + n] == v for n, v in old.items()), "tags")
    tags = {"research/v0.24": tag24, "research/v0.24.1": tip}
    check(all("refs/tags/" + n not in refs for n in tags), "tag collision")
    g("fetch", "--no-tags", url, base)
    for h1, h2 in [(pr["base"]["sha"], base), (pr["base"]["sha"], tag24), (tag24, tip)]:
        g("merge-base", "--is-ancestor", h1, h2)
    tree = g("rev-parse", tip + "^{tree}")
    check(g("merge-tree", "--write-tree", base, tip) == tree, "tree")
    files = g("diff", "--name-status", base, tip).splitlines()
    check(not g("ls-tree", "-r", tip, ".github/workflows"), "workflow")
    archives = {}
    for row in files:
        kind, n = row.split("\t")
        check(kind == "A" or (kind == "M" and n == "AGENTS.md"), "scope")
        check(
            n in ["AGENTS.md", "qfos_memory.py"]
            or n.startswith(
                ("overlays/v0.24/", "overlays/v0.24.1/", "overlays/v0.24-stack/")
            ),
            "unexpected",
        )
        check("/internal/" not in n, "internal")
        payload = git(p, "show", tip + ":" + n)
        check(payload == (W / n).read_bytes(), "local drift " + n)
        if n.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(payload)) as z:
                check(
                    not z.testzip()
                    and all(
                        (W / x).read_bytes() == z.read(x) and not scan(x, z.read(x))
                        for x in z.namelist()
                    ),
                    n,
                )
                archives[n] = mt(payload)
        else:
            check(not scan(n, payload), (n, scan(n, payload)))
    ledger = (S / "Q24S_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
    tail = mt(ledger[-1])
    check(
        tail == "394df6162db79d680de5f640ecc350b73975d3141c68a97fe00b1bca8def7acf"
        and json.loads(ledger[0])["previous"]
        == read(V / "Q24_VERIFICATION.json")["ledger_last"],
        "anchor",
    )
    for f, n in [
        (S / "PORTFOLIO_LEVEL_STATISTICAL_REVIEW.json", 36),
        (V / "Q24_STATISTICAL_REVIEW.json", 9),
    ]:
        a = read(f)
        check(len(a) == n and all(not x["pass"] for x in a.values()), "decisions")
    dest = I / "restore.git"
    if not dest.exists():
        git(I, "init", "--bare", str(dest))
    (dest / "objects/info/alternates").write_text(
        (D.parent / "v0.23/internal/q23.git/objects").as_posix() + "\n",
        encoding="utf8",
        newline="\n",
    )
    bundle = I / "q24-through-stack.bundle"
    if not bundle.exists():
        g(
            "bundle",
            "create",
            str(bundle),
            "refs/heads/research/v024-portfolio",
            "^" + pr["base"]["sha"],
        )
    git(dest, "bundle", "verify", str(bundle))
    git(dest, "bundle", "unbundle", str(bundle))
    for k in tags.values():
        check(
            git(dest, "rev-parse", k + "^{tree}").decode().strip()
            == g("rev-parse", k + "^{tree}"),
            "restore",
        )
        git(
            dest, "rev-list", "--objects", "--missing=error", k, "^" + pr["base"]["sha"]
        )
    report = dict(
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        base=base,
        tip=tip,
        old_base=pr["base"]["sha"],
        tags=tags,
        prior_tags=old,
        commits=g("rev-list", "--reverse", tip, "^" + base).splitlines(),
        tree=tree,
        changes=files,
        archived=archives,
        private=True,
        local_byte_parity=True,
        protected=maininfo["protected"],
        rules=[str(x) if isinstance(x, str) else len(x) for x in [r, b, rules]],
        hooks=0,
        workflows=0,
        deployments=0,
        checks=ci["total_count"],
        external_consumers="VPS UNKNOWN. No operational permission. Prior evidence in LIFECYCLE_MAIN_PREFLIGHT.json.",
        recovery=dict(
            sha256=mt(bundle.read_bytes()),
            requires=pr["base"]["sha"],
            verified_trees=list(tags.values()),
        ),
        prior_tail=tail,
        unchanged_rejections=45,
    )
    (D / "Q241_ACCEPTANCE.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(
        len(files), len(report["commits"]), report["rules"], maininfo["protected"], tree
    )


if __name__ == "__main__":
    main()
