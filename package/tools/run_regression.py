"""Run the original and repair regression tests against a disposable copy."""

import subprocess
import sys
from pathlib import Path


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    if root == Path(__file__).resolve().parents[1] or not (root / "tests").is_dir():
        raise ValueError("select a separate prepared regression directory")
    sys.exit(subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=root))
