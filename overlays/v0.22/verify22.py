"""Verify a review directory with the Python standard library."""

from pathlib import Path
import hashlib, json

root = Path(__file__).resolve().parent


def require(ok, name):
    if not ok:
        raise ValueError(name)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def load(n):
    return json.loads((root / n).read_bytes())


def verify():
    entries = load("SHA256.json")
    for name, h in entries.items():
        path = (root / name).resolve()
        require(
            path.is_relative_to(root)
            and path.relative_to(root).as_posix() == name
            and "internal" not in path.relative_to(root).parts,
            "scope",
        )
        require(digest(path.read_bytes()) == h, name)
    require(
        entries["Q22_PREREGISTRATION.json"]
        == "6a9637045d6daccdf773873929a10370bf97d11ef278a41f648cf36338489922",
        "preregistration",
    )
    r = load("Q22_STRATEGY_REGISTRY.json")
    prev = None
    lines = (root / "Q22_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
    for i, line in enumerate(lines, 1):
        a = json.loads(line)
        require(
            a["sequence"] == i
            and prev == a["prev"]
            and entries[a["evidence"]] == a["source_sha256"]
            and a["registration"] == entries["Q22_PREREGISTRATION.json"],
            "chain",
        )
        prev = digest(line)
    require(
        len(lines) == r["entries"]
        and prev == r["last"]
        and r["ledger_sha256"] == entries["Q22_LOCAL_TRIAL_LEDGER.jsonl"],
        "terminal",
    )
    a = load("Q22_ACCEPTANCE.json")
    require(
        a["authority"]
        == dict.fromkeys(
            "allocation deploy live order position promotion register testnet".split(),
            0,
        ),
        "authority",
    )
    require(all(load("Q22_REPLAY_CHECK.json")["byte_equal"].values()), "replay")
    print("PASS", len(entries), "hashed files,", len(lines), "chained entries")


if __name__ == "__main__":
    verify()
