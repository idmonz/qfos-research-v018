"""Offline clean-room replay of Q25 only using the approved local parents."""

from base25 import D, I, sha, emit, check, sys
from pathlib import Path
import shutil, subprocess, tempfile


def main():
    steps = ["market25.py", "micro25.py", "economy25.py", "stats25.py", "audit25.py"]
    modules = steps + ["base25.py", "Q25_PREREGISTRATION.json"]
    with tempfile.TemporaryDirectory(prefix="q25_replay_", dir=D.parent) as tmp:
        stage = Path(tmp)
        for n in modules:
            shutil.copyfile(D / n, stage / n)
        shutil.copytree(I / "public", stage / "internal/public")
        for n in steps:
            subprocess.run([sys.executable, "-B", n], cwd=stage, check=True)
        outputs = (
            list(stage.glob("*.csv"))
            + list(stage.glob("*.json*"))
            + list((stage / "internal").glob("*.npz"))
        )
        hashes = {
            p.relative_to(stage).as_posix(): sha(p)
            for p in outputs
            if p.name not in modules
        }
        for n, h in hashes.items():
            check(h == sha(D / n), n)
        check(len(hashes) == 13, len(hashes))
        emit(
            "REPLAY_RECEIPT.json",
            dict(steps=steps, inputs={n: sha(D / n) for n in modules}, matched=hashes),
        )
        print("identical", len(hashes))


if __name__ == "__main__":
    main()
