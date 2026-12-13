"""Byte compare all econometric artifacts in a fresh folder."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def replay():
    scripts = ["matrix.py", "stack.py", "validate.py", "breadth.py"]
    with tempfile.TemporaryDirectory(dir=D.parent, prefix="stack_replay_") as tmp:
        root = Path(tmp).resolve()
        if root.parent != D.parent or not root.name.startswith("stack_replay_"):
            raise ValueError("unsafe path")
        for name in scripts + ["ROLE_SPECIFIC_VALIDATION_CONTRACT.json"]:
            (root / name).write_bytes((D / name).read_bytes())
        for name in scripts:
            subprocess.run([sys.executable, "-B", name], cwd=root, check=True)
        hashes = {}
        for f in [
            *root.glob("*.json"),
            *root.glob("*.csv"),
            *(root / "internal").glob("*"),
        ]:
            if f.name.startswith("ROLE_"):
                continue
            n = f.relative_to(root).as_posix()
            if sha(D / n) != sha(f):
                raise ValueError("reproduction " + n)
            hashes[n] = sha(f)
        print(json.dumps(hashes, sort_keys=True))


if __name__ == "__main__":
    replay()
