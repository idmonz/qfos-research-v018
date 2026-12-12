"""Verify Q18 files and unchanged Q14/delta lineage. Standard library only."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def main():
    m=load(ROOT/"PACKAGE_SHA256_v018.json")
    for n,h in m.items():
        if not (ROOT/n).is_file() or sha(ROOT/n)!=h:raise ValueError("release mismatch: "+n)
    parent=load(ROOT/"PACKAGE_SHA256_v014.json")
    for n,h in parent.items():
        if sha(ROOT/n)!=h:raise ValueError("parent mismatch: "+n)
    mapping=load(ROOT/"logs/v018/source_file_mapping.json")
    for r in mapping:
        if sha(ROOT/r["destination"])!=r["sha256"]:raise ValueError("delta mismatch: "+r["destination"])
    # Confirm all delta manifests using original relative paths.
    for v,mp in [(15,"experiments/C10_v15/PACKAGE_SHA256_v015.json"),(16,"experiments/C11_v16/MANIFEST.json"),(17,"experiments/C12_v17/MANIFEST.json")]:
        d=load(ROOT/mp);d=d.get("files",d)
        x={r["source"]:r["sha256"] for r in mapping if r["version"]==v}
        if any(x.get(n)!=h for n,h in d.items()):raise ValueError("delta manifest mismatch")
    a=load(ROOT/"Q18_ACCEPTANCE.json")
    if a["authority"]!=0:raise ValueError("authority mismatch")
    print(json.dumps({"status":"PASS","authority":0,"release_files_verified":len(m)+1,"parent_manifest_files_verified":len(parent),"delta_files_verified":len(mapping)}))
if __name__=="__main__":main()
