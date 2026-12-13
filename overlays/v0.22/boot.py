from pathlib import Path
import sys, os, json, csv, hashlib, datetime, shutil, gzip, zipfile, importlib.metadata, subprocess, re
import numpy as np

D = Path(__file__).resolve().parent
W = D.parents[1]
F = W / "QFOS_Foundation"
R = W / "QFOS_Foundation_R1"
P = W / ".qfos_v021_work/parent"
V = F / "proof/q21/overlays/v0.21"
U = F / "private/integrated"
H = Path.home()
DL = H / "Downloads"
private = D / "internal"
private.mkdir(exist_ok=True)
q21 = "e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c"
AUTH = dict.fromkeys(
    "allocation deploy live order position promotion register testnet".split(), 0
)


def check(b, m):
    if not b:
        raise ValueError(m)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load(p):
    return json.loads((D / p).read_bytes())


def canon(x):
    return json.dumps(
        x,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        default=lambda a: a.item(),
    ).encode()


def sha(p):
    with (D / p).open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def put(p, b):
    p = D / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b if isinstance(b, bytes) else b.encode())


def save(p, x):
    put(p, canon(x) + b"\n")


def once(p, x):
    b = canon(x) + b"\n"
    p = D / p
    if p.exists():
        check(p.read_bytes() == b, "immutable " + p.name)
        return
    with p.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())


def table(p, rows):
    with (D / p).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def git(k, *args):
    return subprocess.check_output(
        [
            "git",
            "-c",
            "core.hooksPath=NUL",
            "-c",
            "gc.auto=0",
            "-C",
            str(F / "proof" / (k + ".git")),
            *args,
        ],
        env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
    )


def blob(k, h, p):
    check(
        not re.search(
            r"(?i)(?:^|[/_.-])r6(?:[/_.-]|$)|hold.?out|credential|\.env|secret", p
        ),
        "restricted",
    )
    return git(k, "show", h + ":" + p)


def checkdisk():
    check(shutil.disk_usage(W).free >= 12 * 2**30, "DISK_STOP")


def checked():
    checkdisk()
    for p, h in load("Q22_SOURCE_LOCK.json")["local_files"].items():
        check(sha(W / p) == h, p)


def dataset():
    checked()
    sys.path.insert(0, str(P / "package/code"))
    from dataset_v11 import verify
    from c7_replay_v11 import signals

    data, m = verify(P / "package/datasets/C8/perp")
    w, o, fc, s, t, *_ = signals(data, m["config"]["evaluation_start"])
    ts = np.array(data["BTCUSDT"]["perp"], float)[t:, 0].astype("int64")
    return data, w, o, fc, s, t, ts


def offline(event, args):
    if event in [
        "socket.connect",
        "socket.sendto",
        "socket.bind",
        "socket.getaddrinfo",
    ]:
        raise PermissionError("offline")


sys.addaudithook(offline)
