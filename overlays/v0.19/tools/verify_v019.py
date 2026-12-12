"""Verify the additive-only Q19 overlay and the exact Q18 input inventory."""

import argparse
import json
from pathlib import Path

from vault_core import decode, file_sha, require

OVERLAY = Path(__file__).resolve().parents[1]
SELF = "PACKAGE_SHA256_v019_OVERLAY.json"


def inventory(root):
    files = {q.relative_to(root).as_posix(): q for q in root.rglob("*") if q.is_file()}
    require(all(not f.is_symlink() for f in files.values()), "symbolic input")
    require(len({n.casefold() for n in files}) == len(files), "case-insensitive collision")
    return files


def check_tree(root, manifest, digest_map):
    found = inventory(root)
    require(set(found) == set(digest_map) | {manifest}, "missing or untracked files")
    for n, digest in digest_map.items():
        require(file_sha(found[n]) == digest, "file digest mismatch: " + n)
    return found


def main():
    p = argparse.ArgumentParser()
    p.add_argument("q18_base", type=Path)
    p.add_argument("--q18-zip", type=Path)
    args = p.parse_args()
    base = decode((OVERLAY/"BASE.json").read_bytes())
    require(base["authority"] == 0 and base["original_files"] == 557, "base authority or inventory")
    q18_manifest = args.q18_base/"PACKAGE_SHA256_v018.json"
    require(file_sha(q18_manifest) == base["original_manifest_sha256"], "pinned Q18 manifest identity")
    q18 = check_tree(args.q18_base, q18_manifest.name, decode(q18_manifest.read_bytes()))
    require(len(q18) == base["original_files"], "Q18 inventory")
    if args.q18_zip is not None:
        require(args.q18_zip.stat().st_size == base["archive_bytes"] and
                file_sha(args.q18_zip) == base["archive_sha256"], "pinned Q18 ZIP identity")
    delta = check_tree(OVERLAY, SELF, decode((OVERLAY/SELF).read_bytes()))
    require(not {n.casefold() for n in q18} & {n.casefold() for n in delta}, "overlay would replace Q18")
    for k in ("Q19_ACCEPTANCE.json", "VAULT_EXPORT_CONTRACT.json", "export_manifest.json", "data_quality_receipt.json"):
        require(decode(delta[k].read_bytes())["authority"] == 0, "overlay authority: " + k)
    require(all(p.suffix.lower() in {".md", ".py", ".js", ".json", ".csv", ".log"} for p in delta.values()),
            "unexpected binary overlay payload")
    private = decode(delta["export_manifest.json"].read_bytes())
    staged = {chunk["file"] for data in private["datasets"] for chunk in data["chunks"]}
    require(not staged & {p.name for p in delta.values()}, "row data in overlay")
    print(json.dumps({"status": "PASS", "authority": 0, "q18_files": len(q18), "overlay_files": len(delta),
                      "overlay_manifest_sha256": file_sha(OVERLAY/SELF), "q18_archive_verified": args.q18_zip is not None}))


if __name__ == "__main__":
    main()
