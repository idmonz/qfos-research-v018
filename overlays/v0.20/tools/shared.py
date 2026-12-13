from pathlib import Path
import json, hashlib, sys

P = Path(__file__).resolve().parents[1]
B = P.parents[1] / "package"
Q = P.parent / "v0.19"
sys.path[:0] = [str(B / "code"), str(Q / "tools")]


def sha(f):
    with open(f, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(f):
    return json.loads(Path(f).read_bytes())


def dump(f, x):
    with Path(f).open("x", encoding="utf8", newline="\n") as g:
        json.dump(x, g, allow_nan=False, indent=2, ensure_ascii=False, sort_keys=True)
        g.write("\n")


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def inputs():
    from dataset_v11 import verify
    from c7_replay_v11 import signals

    data, meta = verify(B / "datasets/C8/perp")
    return data, signals(data, meta["config"]["evaluation_start"])
