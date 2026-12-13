"""Fresh Q26 outputs in a temporary sibling; no network."""

import tempfile, shutil, subprocess, sys
from pathlib import Path
from common26 import D, I, sha, check, emit


def main():
    scripts = [
        "absorb26.py",
        "engine26.py",
        "infer26.py",
        "matrix26.py",
        "audit26.py",
        "register26.py",
    ]
    with tempfile.TemporaryDirectory(dir=D.parent, prefix="replay_26_") as tmp:
        t = Path(tmp)
        for n in scripts + ["common26.py", "SOURCES.json", "REG26.json", "DESIGN.md"]:
            shutil.copyfile(D / n, t / n)
        shutil.copytree(I / "public", t / "internal/public")
        for n in scripts:
            subprocess.run([sys.executable, "-B", n], cwd=t, check=True)
        names = [
            x.name
            for x in t.iterdir()
            if x.suffix in [".csv", ".json", ".jsonl"]
            and x.name not in ["SOURCES.json", "REG26.json"]
        ] + ["internal/ledger.npz", "internal/micro26.npz"]
        hashes = {}
        for n in names:
            check(sha(t / n) == sha(D / n), n)
            hashes[n] = sha(t / n)
        emit("REPLAY.json", dict(scripts=scripts, identical=hashes))
        print("identical", len(hashes))


if __name__ == "__main__":
    main()
