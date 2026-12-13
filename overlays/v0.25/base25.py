from pathlib import Path
import json, csv, io, hashlib, datetime as dt
import sys as sys
import numpy as np

D = Path(__file__).resolve().parent
I = D / "internal"
W = D.parents[1]
V = D.parent / "v0.24"
S = D.parent / "v0.24.1"
P = W / "QFOS_Foundation/proof/q21/overlays/v0.21"
B = W / ".qfos_v021_work"
DAY = 86400000


def read(p):
    return json.loads(Path(p).read_bytes())


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sha(p):
    return digest(Path(p).read_bytes())


def check(ok, label):
    if not ok:
        raise ValueError(label)


REG = sha(D / "Q25_PREREGISTRATION.json")
check(
    REG == "042ce28c589b2ebc29c532ea9b885a5ac435ea2103a6c26b57412d4913612509",
    "registration",
)
reg = read(D / "Q25_PREREGISTRATION.json")
for p, h in reg["inputs"].items():
    check(sha(W / p) == h, p)


def ms(d):
    return int(
        dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp() * 1000
    )


def canon(x):
    return json.dumps(
        x,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        default=lambda y: y.item() if isinstance(y, np.generic) else y.tolist(),
        separators=(",", ":"),
    ).encode()


def write(p, b):
    p = D / p
    if p.exists():
        check(p.read_bytes() == b, "drift " + p.name)
    else:
        p.write_bytes(b)


def emit(p, x):
    write(p, canon(x) + b"\n")


def table(p, rows):
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    write(p, f.getvalue().encode())


def save(n, **a):
    f = io.BytesIO()
    np.savez_compressed(f, **a)
    write(I / n, f.getvalue())


def load(n):
    with np.load(I / n, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def parent(ts):
    with np.load(V / "internal/portfolio.npz") as f:
        ix = np.searchsorted(f["ts"], ts)
        check(np.array_equal(f["ts"][ix], ts), "parent clock")
        out = {}
        for k in ["EQ1", "EQ2"]:
            a = f[k + "_ledger"]
            b = a[ix[0] : ix[-1]]
            scale = 10000 / a[ix[0] - 1, 0]
            out[k] = b
            out[k + "_scale"] = scale
        return out
