from pathlib import Path
import sys as sys, csv as csv, hashlib, io
import numpy as np

D = Path(__file__).resolve().parent
I = D / "internal"
U = D.parent / "v0.25"
W = D.parents[1]
sys.path.insert(0, str(U))
import base25 as b

read = b.read
sha = b.sha
check = b.check
canon = b.canon
DAY = b.DAY
H = 3600000
P = I / "public"


def put(p, data):
    p = D / p
    if p.exists():
        check(p.read_bytes() == data, "drift " + p.name)
    else:
        p.write_bytes(data)


def emit(n, x):
    put(n, canon(x) + b"\n")


def table(n, rows):
    f = io.StringIO(newline="")
    c = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    c.writeheader()
    c.writerows(rows)
    put(n, f.getvalue().encode())


def load(n):
    with np.load(I / n, allow_pickle=False) as z:
        return dict(z)


def save(n, a):
    f = io.BytesIO()
    np.savez_compressed(f, **a)
    put(I / n, f.getvalue())


REG = sha(D / "REG26.json")
check(REG == "ddae5e20d09930f4b47f48172fae727d7701436920fe4810e5d04d0fcdb90180", "lock")
r = read(D / "REG26.json")
check(
    sha(D / "DESIGN.md") == r["policy"] and sha(D / "SOURCES.json") == r["inputs"],
    "policy",
)
for name, rec in read(D / "SOURCES.json").items():
    check(sha(P / name) == rec["sha256"], name)
for name, h in r["local"].items():
    check(sha(U / "internal" / name) == h, name)
for name, h in r["pine"].items():
    check(sha(W / "referneces/tradingview indicators" / name) == h, name)
for name, x in r["code"].items():
    if not (I / name).exists():
        import subprocess

        for suff in ["-review", ""]:
            path = W / "QFOS_Foundation/proof" / (x["repo"] + suff + ".git")
            z = subprocess.run(
                ["git", "-C", str(path), "cat-file", "blob", x["source_blob"]],
                capture_output=True,
            )
            if not z.returncode:
                check(
                    hashlib.sha256(z.stdout).hexdigest() == x["source_sha256"], "module"
                )
                put(I / name, z.stdout)
                break
    check(sha(I / name) == x["source_sha256"], name)
sys.path.insert(0, str(I))
