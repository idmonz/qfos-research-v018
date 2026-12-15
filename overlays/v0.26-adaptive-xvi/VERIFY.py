"""Offline verification for the published, aggregate-only QFOS addendum."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
digest = lambda b: hashlib.sha256(b).hexdigest()

def require(p, m):
    if not p:
        raise SystemExit(m)

def read(name):
    return json.loads((HERE / name).read_bytes())

def main():
    hashes = read("SHA256.json")
    expected = {p.name for p in HERE.iterdir() if p.is_file() and p.name != "SHA256.json"}
    require(expected == set(hashes), "unexpected or missing package file")
    for name, h in hashes.items():
        require(digest((HERE / name).read_bytes()) == h, name)
    p = read("PROVENANCE.json")
    for n in ["PROVENANCE.json", "HEALTH_REGISTRY.json", "HEALTH_RECEIPT.json",
              "PORTFOLIO_RECEIPT.json", "PROSPECTIVE_CONTRACT.json",
              "MARKET_CONDITIONS.json", "MEMORY_APPROVED.json", "BINANCE_SOURCE_RECEIPT.json"]:
        require(type(read(n)["authority"]) is int and read(n)["authority"] == 0, "authority " + n)
    require(p["lab"]["T0"] is None and p["lab"]["qualified_days"] == 0, "incorrect T0")
    reg = read("HEALTH_REGISTRY.json")
    require(len(reg["rows"]) == len({r["uid"] for r in reg["rows"]}) == 41, "registry IDs")
    require(reg["prospective_days"] == 0 and all(
        r["authority"] == 0 and r["current"] in ("DATA_BLOCKED", "INVALID_IMPLEMENTATION")
        for r in reg["rows"]), "unproven health status")
    previous = p["historical_sign_projection"]["parent_sha256"]
    lines = (HERE / "DECAY_RECOVERY.jsonl").read_bytes().splitlines()
    for line in lines:
        r = json.loads(line)
        h = r.pop("hash")
        require(r["prev"] == previous and r["authority"] == 0 and "net90" not in r, "ledger")
        require(digest(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False).encode()) == h,
                "row hash")
        previous = h
    require(len(lines) == 43 and previous == p["historical_sign_projection"]["projected_tail"],
            "ledger size or tip")
    for spec in read("MEMORY_APPROVED.json")["sources"]:
        b = (HERE / spec["name"]).read_bytes()
        require(digest(b) == spec["sha256"], "memory SHA-256")
        require(hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == spec["blob"],
                "memory blob")
    f = read("FUND_SIDECAR_RECEIPT.json")
    require(f["upstream_verified"] and f["synthetic_only"]["fund_row_count"] == 720 and
            f["blocked_real_path"]["fund_row_count"] == 0 and f["invalid_bindings_rejected"] == 3,
            "fund provenance")
    require(all(f[k]["authority"] == f[k]["orders"] == 0 and not f[k]["positions_changed"]
                for k in ("synthetic_only", "blocked_real_path")), "fund authority")
    print(f"PASS {len(hashes)} files, 41 health rows, 43 diagnostics, 0 economic observations or authority")

if __name__ == "__main__":
    main()
