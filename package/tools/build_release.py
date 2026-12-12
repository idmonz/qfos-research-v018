"""Check frozen parent files, seal the release, and verify the finished ZIP."""

import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "PACKAGE_SHA256_v014.json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def files():
    return {p.relative_to(ROOT).as_posix(): p for p in ROOT.rglob("*") if p.is_file()
            and p.name != MANIFEST and "__pycache__" not in p.parts and p.suffix != ".tmp"}


def parent_diff():
    frozen = load(ROOT / "PACKAGE_SHA256_v013.json")
    current = {name: digest(ROOT / name) for name in frozen}
    differences = [{"path": name, "original": frozen[name], "release": current[name]}
                   for name in frozen if frozen[name] != current[name]]
    if {x["path"] for x in differences} != {"code/economic_diagnostics.py"} or len(frozen) != 230:
        raise ValueError(f"unexpected parent file revisions: {differences!r}")
    print(json.dumps({"checked": len(frozen), "unchanged": len(frozen)-len(differences),
                      "patched_parent_files": differences}, indent=2))


def prepatch_comparison():
    results, logs = ROOT / "results", ROOT / "logs"
    for name in ("C7_full", "C8_loao", "C9_local"):
        before = load(logs / "prepatch_manifests" / (name + ".json"))
        after = load(results / name / "manifest.json")
        output_key = "outputs" if name == "C9_local" else "output_hashes"
        if before[output_key] != after[output_key] or before.get("runs") != after.get("runs"):
            raise ValueError(f"pre-/post-ERC patch outputs differ in {name}")
        code_before = before.get("config", before)["code"]
        code_after = after.get("config", after)["code"]
        changed = sorted(k for k, v in code_before.items() if code_after[k] != v)
        if changed != ["economic_diagnostics.py"]:
            raise ValueError(f"unexpected code hash changes: {name}/{changed}")
        print(json.dumps({"research": name, "byte_identical_outputs": before[output_key],
                          "byte_identical_checkpoint_ledgers": before.get("runs"),
                          "changed_code_binding": changed, "status": "PASS"}))


def verify_zip(path, expected):
    prefix = ROOT.name + "/"
    with ZipFile(path) as archive:
        if len(archive.namelist()) != len(expected)+1 or set(archive.namelist()) != {
                prefix + name for name in (*expected, MANIFEST)}:
            raise ValueError("ZIP member inventory")
        if json.loads(archive.read(prefix + MANIFEST)) != expected:
            raise ValueError("ZIP manifest")
        for name, expected_hash in expected.items():
            with archive.open(prefix + name) as item:
                actual_hash = hashlib.file_digest(item, "sha256").hexdigest()
            if actual_hash != expected_hash:
                raise ValueError(f"ZIP CRC or SHA-256 mismatch: {name}")


def seal():
    acceptance = load(ROOT / "P0P1_ACCEPTANCE.json")
    if acceptance["authority"] != 0 or acceptance["status"] != "PASS":
        raise ValueError("P0/P1 acceptance is not complete")
    source_files = files()
    expected = {name: digest(path) for name, path in sorted(source_files.items())}
    manifest = ROOT / MANIFEST
    manifest.write_bytes((json.dumps(expected, indent=2, ensure_ascii=False) + "\n").encode())
    output = ROOT.parent / (ROOT.name + ".zip")
    pending = output.with_suffix(".zip.tmp")
    if output.exists() or pending.exists():
        raise FileExistsError(output if output.exists() else pending)
    with ZipFile(pending, "x", compression=ZIP_DEFLATED, compresslevel=3) as archive:
        for name, path in sorted(source_files.items()):
            compress = ZIP_STORED if path.suffix in {".zip", ".gz", ".parquet"} else ZIP_DEFLATED
            archive.write(path, ROOT.name + "/" + name, compress_type=compress)
        archive.write(manifest, ROOT.name + "/" + MANIFEST)
    verify_zip(pending, expected)
    pending.rename(output)
    archive_hash = digest(output)
    checksum = output.with_suffix(".zip.sha256")
    with checksum.open("x", encoding="utf-8", newline="\n") as receipt:
        receipt.write(f"{archive_hash}  {output.name}\n")
    print(json.dumps({"status": "PASS", "archive": output.name, "bytes": output.stat().st_size,
                      "sha256": archive_hash, "verified_members": len(expected)+1,
                      "package_manifest_sha256": digest(manifest)}, indent=2))


if __name__ == "__main__":
    action = {"parent": parent_diff, "prepatch": prepatch_comparison, "seal": seal,
              "verify": lambda: verify_zip(ROOT.parent / (ROOT.name + ".zip"), load(ROOT / MANIFEST))}
    action[sys.argv[1]]()
