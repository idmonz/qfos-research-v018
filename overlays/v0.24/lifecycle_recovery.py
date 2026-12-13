"""Recheck metadata against restored bundles without opening historical blob contents.
Backup Q21-review..Q23 and Quant's CI fix as incremental packs; no external writes."""

import hashlib
import json
import subprocess as sp

from lifecycle_remote import D, G, I

F = D.parents[1] / "QFOS_Foundation"
Q = D.parent / "v0.23"


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def git(directory, *args, b=None):
    return (
        sp.run(
            [
                "git",
                "-c",
                "core.hooksPath=NUL",
                "-c",
                "gc.auto=0",
                "-c",
                "core.longpaths=true",
                "-C",
                str(directory),
                *args,
            ],
            input=b,
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .strip()
    )


def refs(p, *args):
    return {
        v: k for line in git(p, *args).splitlines() for k, v in [line.split(" ", 1)]
    }


def tree(repo, h):
    return git(repo, "rev-parse", h + "^{tree}")


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def main():
    out = {}
    for k in sorted(G):
        db = F / "proof" / (k + ".git")
        bundle = F / "vault" / (k + ".bundle")
        receipt = read(F / "review" / (k + "_restore.json"))
        check(
            receipt["verified"]
            and receipt["fsck"] == "PASS"
            and not receipt["alternates"],
            k + " restore",
        )
        check(sha(bundle) == receipt["sha256"], k + " hash")
        bundled = refs(db, "bundle", "list-heads", bundle)
        restored = refs(db, "for-each-ref", "--format=%(objectname) %(refname)")
        check(
            bundled == receipt["refs"]
            and all(restored.get(n) == h for n, h in bundled.items()),
            k + " refs",
        )
        git(db, "bundle", "verify", bundle)
        rem = read(I / (k + ".json"))
        heads = {v["sha"] for v in rem["branches"].values()} | {
            v["head_sha"] for v in rem["prs"].values()
        }
        prior = set(bundled.values())
        original = heads & prior
        # Existing isolated restoration proves the bytes; validate every pinned commit object still exists.
        data = git(
            db,
            "cat-file",
            "--batch-check=%(objectname) %(objecttype)",
            b="".join(h + "\n" for h in sorted(original)).encode(),
        )
        check(
            data.splitlines() == [h + " commit" for h in sorted(original)],
            k + " commits",
        )
        result = {
            "original_bundle": receipt["sha256"],
            "original_ref_count": len(bundled),
            "rechecked_pinned_commits": len(original),
            "original_receipt": sha(F / "review" / (k + "_restore.json")),
            "fresh_full_unpack": False,
        }
        remaining = heads - prior
        if k in ("lab", "fast", "quant", "btc"):
            proof = F / "proof" / (k + "-review.git")
            rb = F / "vault" / (k + ".review.bundle")
            r = read(F / "review" / (k + "_candidate.json"))
            check(sha(rb) == r["bundle_sha256"] and r["restored"], k + " review")
            check(
                r["commit"] in refs(proof, "bundle", "list-heads", rb).values(),
                k + " bundle",
            )
            check(tree(proof, r["commit"]) == r["tree"], k + " tree")
            git(proof, "bundle", "verify", rb)
            result.update(
                review_bundle=r["bundle_sha256"],
                review_commit=r["commit"],
                review_tree=r["tree"],
            )
            remaining.discard(r["commit"])
        if k in ("research", "quant"):
            src = Q / "internal" / ("q23.git" if k == "research" else "ci.git")
            ref = "refs/heads/" + (
                "research/v023-frontier"
                if k == "research"
                else "integration/research-foundation"
            )
            base = (
                rem["prs"]["2"]["head_sha"]
                if k == "research"
                else result["review_commit"]
            )
            parent = db if k == "research" else proof
            check(git(parent, "rev-parse", base + "^{commit}") == base, k + " base")
            tip = git(src, "rev-parse", ref)
            check(tip == rem["branches"][ref[11:]]["sha"], k + " pinned")
            git(src, "merge-base", "--is-ancestor", base, tip)
            path = I / (k + "-post-foundation.bundle")
            if not path.exists():
                git(src, "bundle", "create", path, ref, "^" + base)
            check(refs(src, "bundle", "list-heads", path) == {ref: tip}, k + " delta")
            # Restore delta against the independent existing base, using no source-repository objects.
            stage = I / (k + "-delta.git")
            if not stage.exists():
                git(I, "init", "--bare", stage)
                (stage / "objects/info/alternates").write_bytes(
                    ((parent / "objects").as_posix() + "\n").encode()
                )
            git(stage, "bundle", "verify", path)
            git(stage, "bundle", "unbundle", path)
            git(stage, "update-ref", "refs/heads/recovered", tip)
            git(stage, "fsck", "--connectivity-only", "--no-reflogs", tip)
            trees = {}
            for h in sorted(remaining):
                git(stage, "merge-base", "--is-ancestor", h, tip)
                check(tree(stage, h) == tree(src, h), k + " restored tree")
                trees[h] = tree(stage, h)
            result.update(
                delta_name=path.name,
                base=base,
                delta_ref=ref,
                delta_head=tip,
                delta_sha256=sha(path),
                delta_bytes=path.stat().st_size,
                recovered_trees=trees,
                delta_ancestry="PASS",
            )
            remaining.clear()
        check(not remaining, k + " unverified tips")
        result["unique_pins"] = len(heads)
        result["status"] = "PASS"
        out[k] = result
        print(k, len(heads), len(original), flush=True)
    (D / "LIFECYCLE_RECOVERY.json").write_text(
        json.dumps(out, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main()
