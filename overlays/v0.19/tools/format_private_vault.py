"""Group standalone fenced JSON shards into authenticated Vault text files."""

import argparse
import json
import shutil
from pathlib import Path

from vault_core import decode, read_shards, sha

PART_LIMIT = 820_000


def format_part(out, dataset, index, current, count):
    name = f"{dataset}.{index:03d}.md"
    raw = b"".join(current)
    (out/name).write_bytes(raw)
    return {"name": name, "bytes": len(raw), "sha256": sha(raw), "json_blocks": count}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("export", type=Path)
    parser.add_argument("vault_text", type=Path)
    args = parser.parse_args()
    mf = args.export/"export_manifest.json"
    manifest = decode(mf.read_bytes())
    read_shards(args.export, manifest)
    out = args.vault_text
    out.mkdir(exist_ok=False)
    shutil.copyfile(mf, out/mf.name)
    sources = [{"name": mf.name, "bytes": mf.stat().st_size, "sha256": sha(mf.read_bytes()), "json_blocks": 0}]
    for block in manifest["datasets"]:
        current, length, index = [], 0, 0
        for info in block["chunks"]:
            raw = b"\x60\x60\x60json\n"+(args.export/info["file"]).read_bytes()+b"\n\x60\x60\x60\n\n"
            if length + len(raw) > PART_LIMIT:
                sources.append(format_part(out, block["kind"], index, current, len(current)))
                current, length, index = [], 0, index+1
            current.append(raw)
            length += len(raw)
        if current:
            sources.append(format_part(out, block["kind"], index, current, len(current)))
    (out/"vault_bundles.json").write_text(json.dumps(sources, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"files": len(sources), "json_blocks": sum(r["json_blocks"] for r in sources)}))


if __name__ == "__main__":
    main()
