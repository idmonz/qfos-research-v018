"""Offline pinned QFOS lookup. Only 'update' without --graph reads remote metadata."""

import argparse
import csv
import datetime
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = "1ed6c6e45dd15b2b508bb9dcb607314770d789ad5a2ca039234170023e28397c"
BASE = "a3142392efae68f4eb2792a650d3fd07afe353ee9c339bc4e084d537ffb271fc"
BLOCK = re.compile(
    r"(?i)(?:^|[/_.-])r6(?:[/_.-]|$)|hold.?out|sealed|protected|credentials?|secret|\.env"
)


def ensure(ok, msg):
    if not ok:
        raise ValueError(msg)


def encoded(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(p):
    return json.loads(Path(p).read_bytes())


def checkid(h, length=40):
    ensure(
        isinstance(h, str) and re.fullmatch("[a-f0-9]{" + str(length) + "}", h),
        "invalid hash",
    )
    return h


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
        fp.write(data)
        fp.flush()
        os.fsync(fp.fileno())
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def exact(p, h):
    ensure(p.is_file() and not p.is_symlink(), "missing source " + p.name)
    b = p.read_bytes()
    ensure(digest(b) == h, "source drift " + p.name)
    return b


def safe(n):
    return not BLOCK.search(n)


@contextmanager
def locked(root):
    root.mkdir(exist_ok=True)
    ensure(root.resolve().parent == root.parent.resolve(), "unsafe cache")
    with (root / "LOCK").open("a+b") as f:
        if os.name == "nt":
            import msvcrt

            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)


class Store:
    """Immutable content-addressed index, one active pointer and one previous pointer."""

    def __init__(self, root):
        self.root = root

    def get(self):
        for n in ["CURRENT", "PREVIOUS"]:
            try:
                h = checkid((self.root / n).read_text().strip(), 64)
                value = json.loads(exact(self.root / (h + ".json"), h))
                ensure(
                    value["schema"] == 1
                    and value["repos"]
                    and digest(encoded(value["catalog"])) == value["key"],
                    "schema",
                )
                return h, value, n
            except (ValueError, OSError, KeyError, TypeError):
                pass
        if any((self.root / n).exists() for n in ("CURRENT", "PREVIOUS")):
            raise ValueError("no valid index. Use verified copy")
        return None, None, "FROZEN"

    def publish(self, value, expected):
        b = encoded(value)
        h = digest(b)
        with locked(self.root):
            prev, _, mode = self.get()
            ensure(prev == expected, "concurrent update lost race. Refresh again")
            atomic(self.root / ".gitignore", b"*\n")
            dst = self.root / (h + ".json")
            if not dst.exists() or digest(dst.read_bytes()) != h:
                atomic(dst, b)
            ensure(json.loads(exact(dst, h)) == value, "candidate invalid")
            if prev and mode == "CURRENT":
                atomic(self.root / "PREVIOUS", prev.encode())
            if prev is None:
                atomic(self.root / "PREVIOUS", h.encode())
            atomic(self.root / "CURRENT", h.encode())
        return h


def refs(raw):
    repos = {}
    for k, v in raw["core"].items():
        ensure(re.fullmatch("[a-z0-9_.-]+", v["repo"]), "repo")
        branches = {name: checkid(h) for name, h in v["branches"].items() if safe(name)}
        prs = {}
        for n, p in v["pr"].items():
            if safe(p["head"]) and safe(p["base"]):
                ensure(p["state"] in ("open", "closed") and n.isdigit(), "PR schema")
                prs[n] = {
                    key: p[key]
                    for key in [
                        "head",
                        "base",
                        "head_sha",
                        "base_sha",
                        "draft",
                        "merged",
                        "state",
                    ]
                }
                checkid(p["head_sha"])
                checkid(p["base_sha"])
        ensure(branches and "main" in branches, "incomplete branch data")
        repos[k] = {"repo": v["repo"], "branches": branches, "pr": prs}
    return repos


def online(snapshot):
    def pages(repo, path):
        root = "repos/idmonz/" + repo + "/"

        def fetch():
            cmd = [
                "gh",
                "api",
                "--method",
                "GET",
                root + path,
                "-f",
                "per_page=100",
                "--paginate",
                "--slurp",
            ]
            return [
                x
                for page in json.loads(subprocess.check_output(cmd, timeout=180))
                for x in page
            ]

        return fetch()

    out = {}
    for k, v in snapshot.items():
        r = v["repo"]
        heads = {x["name"]: x["commit"]["sha"] for x in pages(r, "branches")}
        pr = {
            str(p["number"]): {
                "head": p["head"]["ref"],
                "base": p["base"]["ref"],
                "head_sha": p["head"]["sha"],
                "base_sha": p["base"]["sha"],
                "state": p["state"],
                "draft": p["draft"],
                "merged": p["merged_at"] is not None,
            }
            for p in pages(r, "pulls?state=all")
        }
        out[k] = {"repo": r, "branches": heads, "pr": pr}
    return refs({"core": out})


def delta(old, new):
    ensure(set(old) == set(new), "repo set incomplete")
    events = []
    for k, a in old.items():
        b = new[k]
        ensure(a["repo"] == b["repo"], "wrong repository")
        for group in ["branches", "pr"]:
            for name in sorted(set(a[group]) | set(b[group])):
                before = a[group].get(name)
                after = b[group].get(name)
                if before != after:
                    events.append(
                        {
                            "repo": k,
                            "kind": group,
                            "name": name,
                            "old": before,
                            "new": after,
                            "alert": "REF_REMOVED"
                            if after is None
                            else "HEAD_DRIFT_REVIEW"
                            if group == "branches"
                            else "PR_STATE_REVIEW",
                        }
                    )
    return events


def load_backend(source):
    exact(source / "memory.py", ENGINE)
    spec = importlib.util.spec_from_file_location(
        "pinned_memory_engine", source / "memory.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def numeric(x):
    return tuple(int(k) for k in re.findall("[0-9]+", x)) or (0,)


class Lookup:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.store = Store(self.root / ".qfos_memory")
        self.specs = []
        for path in sorted(
            (self.root / "overlays").glob("v*/MEMORY_APPROVED.json"),
            key=lambda p: numeric(p.parent.name),
        ):
            ensure(
                path.resolve().parent.parent == self.root / "overlays",
                "unsafe descriptor",
            )
            self.specs.append((path.parent, read(path)))
        ensure(self.specs, "missing publication registry")
        self.seed, base = self.specs[0]
        for folder, descriptor in self.specs:
            manifest = folder / "SHA256.json"
            if manifest.is_file() and "MEMORY_APPROVED.json" in read(manifest):
                exact(
                    folder / "MEMORY_APPROVED.json",
                    read(manifest)["MEMORY_APPROVED.json"],
                )
        frozen = self.root / base["engine"]
        ensure(frozen.resolve().parent == self.root / "overlays", "unsafe frozen path")
        hashes = json.loads(exact(frozen / "SHA256.json", BASE))
        for name, h in hashes.items():
            ensure(Path(name).name == name, "unsafe path")
            exact(frozen / name, h)
        self.engine = load_backend(frozen)
        self.graph = self.engine.get("GIT_RESEARCH_GRAPH")
        self.original = refs(self.graph)
        self.head, idx, self.mode = self.store.get()
        # An immutable release can carry a read-only archive of changed refs.
        reference = self.original
        snapshot_time = self.graph["time"]
        self.integrations = {}
        for _, spec in self.specs:
            snap = spec.get("snapshot")
            if snap:
                updates = refs({"core": snap["repos"]})
                reference = reference | updates
                snapshot_time = snap["time"]
                self.integrations.update(snap.get("integrations", {}))
        recorded = delta(self.original, reference)
        self.catalog = self.build()
        self.key = digest(encoded(self.catalog))
        self.index = idx or {
            "schema": 1,
            "repos": reference,
            "events": recorded,
            "time": snapshot_time,
            "catalog": self.catalog,
            "key": self.key,
        }
        self.catalog_state = (
            "CURRENT" if self.index["key"] == self.key else "INDEX_PENDING_REFRESH"
        )
        if idx:
            ensure(digest(encoded(idx["catalog"])) == idx["key"], "cache drift")
        self.mount = (
            self.catalog if self.catalog_state != "CURRENT" else self.index["catalog"]
        )

    def build(self):
        seed, base = self.specs[0]
        versions = base["releases"]
        records = {}

        def append(group, v, h, r, kind, i):
            checkid(h)
            model = str(
                r.get("id") or r.get("model") or r.get("arm") or r.get("pr") or i
            )
            uid = ":".join([v, h, group, model, digest(encoded([kind, i, r]))[:20]])
            records.setdefault(group, []).append(
                {**r, "version": v, "commit": h, "uid": uid}
            )

        for group, n in {
            "solution": "HISTORICAL_SOLUTION_REGISTRY",
            "method": "RESEARCH_METHODOLOGY_REGISTRY",
            "failure": "FAILURE_MEMORY",
            "lineage": "ECONOMIC_MECHANISM_LINEAGE",
            "portfolio": "PORTFOLIO_RESEARCH_REGISTRY",
            "mechanism": "QFOS_BREAKTHROUGH_AND_FAILURE_MAP",
        }.items():
            for i, r in enumerate(self.engine.get(n)):
                v = r.get("version", "Q23")
                h = versions.get(v, versions["Q18"])
                if v not in versions:
                    v = "Q18.legacy." + str(v)
                if group == "solution" and r.get("sha"):
                    h = r["sha"]
                append(group, v, h, r, n, i)
        for number, row in self.engine.get("HISTORICAL_CONCORDANCE")["reports"].items():
            append(
                "history",
                "Q18",
                versions["Q18"],
                row | {"id": number},
                "HISTORICAL_CONCORDANCE",
                number,
            )
        for i, r in enumerate(
            json.loads(exact(seed / "MEMORY_ARCHIVE.json", base["catalog_sha256"]))
        ):
            ensure(versions[r["version"]] == r["commit"], "reference mismatch")
            append("portfolio", r["version"], r["commit"], r, r["evidence"], i)
        for v in ("Q22", "Q23"):
            folder = self.root / "overlays" / ("v0." + v[1:])
            f = folder / (v + "_LOCAL_TRIAL_LEDGER.jsonl")
            if f.is_file():
                checksum = (
                    self.engine.get("Q23_PREREGISTRATION")["Q22"][f.name]
                    if v == "Q22"
                    else read(folder / "SHA256.json")[f.name]
                )
                for i, line in enumerate(exact(f, checksum).splitlines()):
                    record = json.loads(line)
                    append("trial", v, versions[v], record, f.name, i)
        for d, spec in self.specs:
            for src in spec["sources"]:
                n = src["name"]
                v = src["version"]
                h = src["commit"]
                group = src["group"]
                ensure(
                    Path(n).name == n
                    and safe(n)
                    and n.endswith((".json", ".jsonl", ".csv")),
                    "unsafe registration",
                )
                b = exact(d / n, src["sha256"])
                ensure(
                    hashlib.sha1(
                        b"blob " + str(len(b)).encode() + b"\0" + b
                    ).hexdigest()
                    == src["blob"],
                    "blob mismatch",
                )
                if n.endswith(".csv"):
                    items = [
                        {"id": x["model"], "metrics": x}
                        for x in csv.DictReader(io.StringIO(b.decode("utf-8-sig")))
                    ]
                elif n.endswith(".jsonl"):
                    items = [json.loads(l) for l in b.splitlines()]
                else:
                    items = json.loads(b)
                    if src.get("families"):
                        hypotheses = items["hypotheses"]
                        items = [
                            {
                                "id": key,
                                "parent": [key.split("_")[0]] if "_" in key else [],
                                "family": family,
                                "definition": hypotheses[key.split("_")[-1]],
                                "decision": "PREREGISTERED_NO_PROMOTION",
                            }
                            for family, keys in items["families"].items()
                            for key in keys
                        ]
                    if isinstance(items, dict):
                        items = [{"id": k, "result": r} for k, r in items.items()]
                for i, r in enumerate(items):
                    append(group, v, h, r | {"origin": n, "blob": src["blob"]}, n, i)
                    if group == "stats" and r.get("result", {}).get("pass") is False:
                        result = r["result"]
                        append(
                            "failure",
                            v,
                            h,
                            {
                                "id": r["id"],
                                "type": "GATES_NOT_MET",
                                "failed_gates": result["failed_gates"],
                                "stat_uid": records[group][-1]["uid"],
                                "origin": n,
                                "blob": src["blob"],
                                "authority": 0,
                            },
                            n,
                            i,
                        )
        for group, rows in records.items():
            ensure(
                len(rows) == len({r["uid"] for r in rows}),
                "duplicate identity " + group,
            )
        latest = {}
        for row in records["method"]:
            key = row["id"]
            if key not in latest or numeric(row["version"]) > numeric(
                latest[key]["version"]
            ):
                latest[key] = row
        for group in ("failure", "method", "mechanism"):
            for row in records[group]:
                current = latest.get(row["id"])
                if current and numeric(row["version"]) < numeric(current["version"]):
                    row["historical_only"] = True
                    row["recheck_method_uid"] = current["uid"]
        return records

    def update(self, src=None):
        new = refs(read(src)) if src else online(self.original)
        events = delta(self.index["repos"], new)
        # In case the hosted CI branch moves, never assume a historical pin still exists.
        if src is None:
            for event in tuple(events):
                if (event["repo"], event["name"]) == (
                    "quant",
                    "integration/research-foundation",
                ) and event["new"]:
                    data = subprocess.check_output(
                        [
                            "gh",
                            "api",
                            "--method",
                            "GET",
                            "repos/idmonz/quant_alpha_local_bootstrap/contents/pyproject.toml?ref="
                            + event["new"],
                            "-H",
                            "Accept: application/vnd.github.raw+json",
                        ],
                        timeout=90,
                    ).decode()
                    extra = self.engine.regression(
                        "quant", event["name"], event["old"], event["new"], data
                    )
                    if "RUFF_PIN_LOST" in extra:
                        events.append(event | {"alert": "RUFF_PIN_LOST"})
        package = {
            "schema": 1,
            "time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "repos": new,
            "events": self.index["events"] + events,
            "catalog": self.catalog,
            "key": self.key,
        }
        if self.mode == "CURRENT" and not events and self.key == self.index["key"]:
            return {"unchanged": True, "head": self.head}
        h = self.store.publish(package, self.head)
        return {
            "head": h,
            "previous": self.head,
            "changed": len(events),
            "alerts": events,
        }

    def verify(self):
        historical = self.engine.audit()
        return {
            "frozen_engine": historical,
            "mode": self.mode,
            "generation": self.head,
            "as_of": self.index["time"],
            "catalog_state": self.catalog_state,
            "catalog_hash": self.key,
            "counts": {k: len(v) for k, v in self.mount.items()},
            "events": len(self.index["events"]),
            "authority": 0,
        }

    def audit_git(self, repo):
        """Compare the five historical tables and reviewed overlay sources to local Git."""
        allow = {
            "package/experiments/C7_R1/actual_primary_metrics.csv",
            "package/results/C12_portfolio/metrics.csv",
            "overlays/v0.19/registry/C13_trial_delta.csv",
            "overlays/v0.20/metrics.csv",
            "overlays/v0.21/execution_clock.csv",
        }
        files = {}

        def fetch(h, name, blob):
            obj = checkid(h) + ":" + name
            data = subprocess.check_output(
                ["git", "-C", str(repo), "cat-file", "blob", obj],
                env={
                    **os.environ,
                    "GIT_NO_LAZY_FETCH": "1",
                    "GIT_NO_REPLACE_OBJECTS": "1",
                },
                timeout=30,
            )
            ensure(
                hashlib.sha1(
                    b"blob " + str(len(data)).encode() + b"\0" + data
                ).hexdigest()
                == blob,
                "source blob",
            )
            files[obj] = digest(data)
            return data

        archive = read(self.seed / "MEMORY_ARCHIVE.json")
        ensure({a["evidence"] for a in archive} == allow, "archive paths")
        for name in sorted(allow):
            rows = [a for a in archive if a["evidence"] == name]
            pins = {(r["commit"], r["blob"]) for r in rows}
            ensure(len(pins) == 1, "archive pins")
            h, blob = pins.pop()
            data = fetch(h, name, blob)
            raw = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
            ensure(len(raw) == len(rows), "row count")
            for i, (src, row) in enumerate(zip(raw, rows), start=2):
                ensure(
                    row["line"] == i
                    and row["id"] == (src.get("model") or src.get("cell_id")),
                    "archive id",
                )
                ensure(
                    all(src[k] == v for k, v in row["metrics"].items()),
                    "archive metrics",
                )
        for d, s in self.specs:
            for source in s["sources"]:
                name = (d / source["name"]).relative_to(self.root).as_posix()
                data = fetch(source["commit"], name, source["blob"])
                ensure(digest(data) == source["sha256"], "reviewed source drift")
        return {"verified": files, "historical_rows": len(archive)}

    def module(self, x):
        now = self.index["repos"][x["repo"]]["branches"].get(x["branch"])
        ok = (
            self.mode == "CURRENT"
            and self.catalog_state == "CURRENT"
            and now == x["commit"]
            and x["status"] == "VERIFIED_REUSABLE"
        )
        return x | {
            "at_snapshot": now,
            "pin_status": x["status"],
            "status": "VERIFIED_REUSABLE" if ok else "PIN_ONLY_REVIEW_REF",
            "scope_note": "Old evidence only. No approval attached to different refs.",
        }

    def branch_records(self):
        assets = self.engine.get("QFOS_RESEARCH_FRONTIER_INDEX")["assets"]
        keys = set()
        for entry in assets:
            if entry["status"] == "PROTECTED" or not safe(entry["branch"]):
                continue
            k = entry["repo"]
            b = entry["branch"]
            h = entry["commit"]
            keys.add((k, b, h))
            refs = self.index["repos"][k]
            merged = [
                n for n, v in refs["pr"].items() if v["merged"] and v["head_sha"] == h
            ]
            yield {
                "repo": k,
                "branch": b,
                "commit": h,
                "scope": entry["scope"],
                "domain": entry["domain"],
                "snapshot_status": entry["status"],
                "current": refs["branches"].get(b),
                "archived": refs["branches"].get(b) != h,
                "merged_pr": merged,
                "tree": entry.get("tree"),
            }
        for event in self.index["events"]:
            if event["kind"] != "branches":
                continue
            k = event["repo"]
            b = event["name"]
            for h in [event["old"], event["new"]]:
                if not h or (k, b, h) in keys:
                    continue
                keys.add((k, b, h))
                refs = self.index["repos"][k]
                yield {
                    "repo": k,
                    "branch": b,
                    "commit": h,
                    "current": refs["branches"].get(b),
                    "archived": refs["branches"].get(b) != h,
                    "merged_pr": [
                        n
                        for n, v in refs["pr"].items()
                        if v["merged"] and v["head_sha"] == h
                    ],
                    "status": "REVIEW_REQUIRED",
                }

    def search(self, cmd, q="", limit=5, version=None):
        if cmd == "verify":
            return self.verify()
        if cmd == "start":
            return {
                s: self.search(s, q, 2, version)
                for s in [
                    "solution",
                    "frontier",
                    "method",
                    "failure",
                    "lineage",
                    "portfolio",
                    "mechanism",
                    "stats",
                ]
            } | {"preflight": self.verify(), "alerts": self.index["events"][-5:]}
        if cmd == "history" and q.isdigit():
            return next((r for r in self.mount["history"] if r["id"] == q.zfill(2)), {})
        if cmd == "pr":
            repo, n = q.split("#")
            r = self.index["repos"][repo]["pr"].get(n)
            changes = [
                e
                for e in self.index["events"]
                if e["repo"] == repo and e["kind"] == "pr" and e["name"] == n
            ]
            if r is None and not changes:
                return {}
            item = r or changes[-1]["old"]
            return item | {
                "history": changes,
                "integration_receipt": self.integrations.get(q),
                "removed": r is None,
                "parents": self.graph["core"][repo]["ancestry"].get(item["head_sha"]),
            }
        if cmd == "versions":
            return {
                "known": self.specs[0][1]["releases"],
                "indexed": [v for _, s in self.specs for v in s["sources"]],
                "note": "review records only, no trading authority",
            }
        if cmd == "frontier":
            rows = [
                self.module(x)
                for x in self.engine.get("QFOS_RESEARCH_FRONTIER_INDEX")["modules"]
                if safe(x["branch"]) and safe(x["path"])
            ]
        elif cmd == "branch":
            rows = list(self.branch_records())
            for row in rows:
                row["integrated_via"] = [
                    pr
                    for pr, info in self.integrations.items()
                    if info["head"] == row["commit"] and pr.split("#")[0] == row["repo"]
                ]
        elif cmd == "events":
            rows = list(reversed(self.index["events"]))
        elif cmd == "uid":
            return next(
                (r for a in self.mount.values() for r in a if r["uid"] == q), None
            )
        elif cmd == "latest":
            rows = self.mount["portfolio"]
        else:
            rows = self.mount.get(cmd, [])
        if version:
            rows = [x for x in rows if x.get("version") == version]
        if q:
            if len(q) == 1 or cmd == "latest":
                rows = [
                    x
                    for x in rows
                    if str(x.get("id", x.get("model", x.get("arm", "")))).lower()
                    == q.lower()
                ]
            else:
                rows = self.engine.retrieve(rows, q)
        rows = sorted(
            rows,
            key=lambda x: (
                str(x.get("id", x.get("model", x.get("arm", "")))).lower() == q.lower(),
                numeric(x.get("version", "")),
            ),
            reverse=True,
        )
        if cmd == "latest":
            rows = [r for r in rows if str(r["id"]).lower() == q.lower()]
            if rows:
                rows = [r for r in rows if r["version"] == rows[0]["version"]]
        return rows[:limit] if limit else rows


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "cmd",
        choices=[
            "start",
            "verify",
            "audit-git",
            "update",
            "solution",
            "method",
            "failure",
            "lineage",
            "portfolio",
            "mechanism",
            "branch",
            "frontier",
            "history",
            "pr",
            "events",
            "versions",
            "latest",
            "uid",
            "trial",
            "stats",
            "cost",
            "matched",
        ],
    )
    p.add_argument("query", nargs="?", default="")
    p.add_argument("--limit", type=int, default=5, help="0 = all")
    p.add_argument("--version")
    p.add_argument("--graph", type=Path, help="existing read-only graph for update")
    a = p.parse_args()
    ensure(a.limit >= 0, "negative limit")
    m = Lookup()
    if a.cmd == "update":
        result = m.update(a.graph)
    elif a.cmd == "audit-git":
        result = m.audit_git(a.query or ROOT)
    else:
        result = m.search(a.cmd, a.query, a.limit, a.version)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
