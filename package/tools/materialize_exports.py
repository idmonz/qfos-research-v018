"""Reproduce Vault inspector downloads from the authorized, saved HTML sources."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = ROOT / "source_provenance"
EXPORTS = ROOT / "exports"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def load(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    vault = load(ROOT / "specs/C8_vault_spec.json")
    parent = load(ROOT / "registry/C7_page_manifest.json")
    prior = {record["symbol"]: record for record in parent["assets"]}
    receipts = sorted(PROVENANCE.glob("*.receipt.json"))
    require(len(receipts) == 10, "expected ten Vault receipts")
    specs = {(r["symbol"], r["kind"]): r for r in vault["arrays"]}
    inventory = {}
    cover = set()
    for path in receipts:
        receipt = load(path)
        name, symbol = receipt["name"], receipt["symbol"]
        html = (ROOT / receipt["local_html"]).read_bytes()
        require(len(html) == receipt["html_bytes"] and sha(html) == receipt["html_sha256"],
                f"HTML integrity: {name}")
        if name.endswith("_carry"):
            match = re.search(rb'<script type="application/json" id="data">(.*?)</script>', html, re.S)
            require(match is not None, f"carry JSON script is absent: {name}")
            data = next(value for value in json.loads(match[1]) if value["symbol"] == symbol)
            # The carry button serializes a parsed symbol object with JSON.stringify.
            payload = compact(data)
            require(payload in match[1], f"carry serialization differs from embedded bytes: {name}")
            method = "carry button JSON.stringify, byte-matched to embedded object"
        else:
            require(sha(html) == prior[symbol]["html_sha256"], f"frozen inspector digest: {name}")
            match = re.search(rb'<script id="qfos-raw" type="application/json">(.*?)</script>', html, re.S)
            require(match is not None, f"raw JSON script is absent: {name}")
            # The button puts the script's original textContent directly into a Blob.
            payload = match[1]
            data = json.loads(payload)
            method = "perpetual button qfos-raw textContent bytes"
        require(data["symbol"] == symbol, f"export symbol: {name}")
        verified = {}
        for kind, evidence in receipt["arrays"].items():
            key = symbol, kind
            record, values = specs[key], data[kind]
            require(key not in cover, f"duplicate array: {key}")
            cover.add(key)
            digest = sha(compact(values))
            require((digest, len(values), receipt["page_id"]) ==
                    (record["sha256"], record["rows"], record["page"]), f"array identity: {key}")
            require(evidence["exact_ordered_json_match"] and evidence["rows"] == len(values),
                    f"independent Page block agreement: {key}")
            offset = 0
            for chunk in evidence["chunks"]:
                require(chunk["offset"] == offset and chunk["rows"] > 0, f"chunk offset: {key}")
                offset += chunk["rows"]
            require(offset == len(values), f"chunk coverage: {key}")
            verified[kind] = {"sha256": digest, "rows": len(values), "chunks": len(evidence["chunks"])}
        target = EXPORTS / (name + ".json")
        EXPORTS.mkdir(exist_ok=True)
        if target.exists():
            require(target.read_bytes() == payload, f"existing export differs: {target}")
        else:
            with target.open("xb") as output:
                output.write(payload)
        inventory[name] = {"file": target.relative_to(ROOT).as_posix(), "sha256": sha(payload),
                           "bytes": len(payload), "method": method, "source_page": receipt["page_id"],
                           "parent": receipt["html_parent"], "html_sha256": sha(html), "arrays": verified}
    require(cover == set(specs), "incomplete Vault inventory")
    print(json.dumps({"status": "PASS", "authority": 0, "files": inventory,
                      "arrays": len(cover), "rows": sum(specs[key]["rows"] for key in cover)}, indent=2))


if __name__ == "__main__":
    main()
