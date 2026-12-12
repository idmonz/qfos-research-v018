"""Independent archive/hash and frozen-source verification, no network."""
import argparse, pathlib, hashlib, json, zipfile
def digest(b):return hashlib.sha256(b).hexdigest()
def audit(parent,prior=None):
    with zipfile.ZipFile(parent) as z:
        paths=z.namelist()
        if len(set(paths))!=len(paths):raise ValueError("duplicate archive path")
        root=paths[0].split('/')[0]+'/'
        if any(not n.startswith(root) for n in paths):raise ValueError("mixed root")
        read=lambda p:z.read(root+p)
        m=json.loads(read('PACKAGE_SHA256_v014.json'))
        if set(paths)!={root+n for n in m}|{root+'PACKAGE_SHA256_v014.json'}:raise ValueError("manifest coverage")
        for n,h in m.items():
            with z.open(root+n) as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError(n)
        a=json.loads(read('P0P1_ACCEPTANCE.json'))
        dd=a['gates']['p0_exact_exports_and_raw_lake']['evidence']['details']
        frozen=json.loads(read('experiments/C9_v13/vault_receipt.json'))['arrays']
        nrows=0
        for e in frozen:
            k=e['symbol']+'/'+e['kind'];d=dd[k];r=json.loads(read('exports/'+d['export']))[e['kind']]
            h=digest(json.dumps(r,separators=(',',':'),ensure_ascii=False).encode())
            if len(r)!=e['rows'] or h!=e['observed_sha256'] or h!=d['sha256']:raise ValueError(k)
            nrows+=len(r)
        if len(frozen)!=20 or nrows!=44248:raise ValueError('raw coverage')
        old=json.loads(read('PACKAGE_SHA256_v013.json'))
        changed=[n for n,h in old.items() if m.get(n)!=h]
        if changed!=['code/economic_diagnostics.py']:raise ValueError(changed)
        if prior:
            with zipfile.ZipFile(prior) as p:
                r=p.namelist()[0].split('/')[0]+'/'
                if json.loads(p.read(r+'PACKAGE_SHA256_v013.json'))!=old:raise ValueError('parent manifest')
                for n,h in old.items():
                    if digest(p.read(r+n))!=h:raise ValueError('prior '+n)
        return dict(status='PASS',authority=0,package_sha256=hashlib.file_digest(pathlib.Path(parent).open('rb'),'sha256').hexdigest(),files=len(m),source_arrays=len(frozen),source_rows=nrows,prior_manifest_files=len(old),changed=changed,prior_zip_verified=bool(prior))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent');p.add_argument('--prior');a=p.parse_args();print(json.dumps(audit(a.parent,a.prior),indent=2))
