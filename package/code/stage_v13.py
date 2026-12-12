"""Resumable, page-by-page local vault staging. Never claims full import for partial evidence.
Only reads explicit local files. Single writer, no credentials or network.
"""
import argparse,pathlib
from collect import canon,sha,put,load
from lake_v12 import DEFAULT,expected,inspect_export,check_array,import_lake


def stage(source,root,spec_path=DEFAULT):
    source,root=map(pathlib.Path,(source,root));spec=load(spec_path);want=expected(spec);root.mkdir(parents=True,exist_ok=True);obj=root/'objects';obj.mkdir(exist_ok=True);mp=root/'manifest.json';cfg=sha(canon(spec));m=load(mp) if mp.exists() else dict(spec_hash=cfg,records={},authority=0)
    if m['spec_hash']!=cfg or m.get('authority')!=0:raise ValueError('stage identity')
    if mp.exists():
        check=dict(m);h=check.pop('manifest_sha256',None)
        if h!=sha(canon(check)):raise ValueError('stage manifest integrity')
    def verified(name):
        if not isinstance(name,str) or len(name)!=64 or any(c not in '0123456789abcdef' for c in name):raise ValueError('object name')
        b=(obj/(name+'.raw')).read_bytes()
        if sha(b)!=name:raise ValueError('stage object tamper')
        return b
    for key,r in m['records'].items():
        s,k=key.split('/');b=verified(r['export_sha256']);a,arrays=inspect_export(b)
        if a!=s or (s,k) not in want or r['array_sha256']!=want[s,k]['sha256']:raise ValueError('stage lineage')
        check_array(arrays[k],want[s,k])
    rejected=[]
    def save():
        m.pop('manifest_sha256',None);m['missing']=sorted(s+'/'+k for s,k in want if s+'/'+k not in m['records']);m['rows']=sum(r['rows'] for r in m['records'].values());m['status']='READY_FOR_FULL_IMPORT' if not m['missing'] else 'PARTIAL_EXPORTS';m['manifest_sha256']=sha(canon(m));put(mp,canon(m))
    for p in sorted(source.iterdir()):
        if not p.is_file() or p.suffix.lower() not in ('.json','.md','.html','.txt'):continue
        try:
            b=p.read_bytes();s,arrays=inspect_export(b);h=sha(b);new={}
            for k,rows in arrays.items():
                if (s,k) not in want:raise ValueError('unexpected array')
                e=want[s,k];check_array(rows,e);key=s+'/'+k
                if key in m['records']:
                    # Duplicate exact array may come from a different export envelope; keep original receipt.
                    if m['records'][key]['array_sha256']!=e['sha256']:raise ValueError('conflicting array')
                    continue
                new[key]=dict(export_sha256=h,array_sha256=e['sha256'],rows=len(rows),source_page=e['page'])
            if not arrays:raise ValueError('no arrays')
            if new:
                q=obj/(h+'.raw');
                if q.exists():verified(h)
                else:put(q,b)
                m['records'].update(new);save()
        except (ValueError,KeyError,UnicodeError) as e:rejected.append(dict(file=p.name,error=str(e)))
    save();return m,rejected

def finalize(root,out,spec_path=DEFAULT):
    root=pathlib.Path(root);empty=root/'_empty';empty.mkdir(exist_ok=True);m,_=stage(empty,root,spec_path)
    if m['missing']:raise ValueError('missing arrays: '+str(m['missing']))
    # Normalize one export per asset to avoid overlap among original envelopes.
    # Original byte objects remain in stage, linked by manifest; derived envelopes are not wire bytes.
    from dataset_v11 import compact
    a={}
    for key,r in m['records'].items():
        s,k=key.split('/');_,x=inspect_export((root/'objects'/(r['export_sha256']+'.raw')).read_bytes());a.setdefault(s,{'symbol':s})[k]=x[k]
    ex=root/'derived_exports';ex.mkdir(exist_ok=True)
    for s,x in a.items():
        p=ex/(s+'.json');b=compact(x)
        if p.exists() and p.read_bytes()!=b:raise ValueError('derived export conflict')
        put(p,b)
    return import_lake(ex,out,spec_path)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['stage','finalize']);p.add_argument('root');p.add_argument('--exports');p.add_argument('--lake');a=p.parse_args()
    if a.command=='stage':
        if not a.exports:p.error('--exports required')
        m,r=stage(a.exports,a.root);print(canon({'manifest':m,'rejected':r}).decode())
    else:
        if not a.lake:p.error('--lake required')
        print(canon(finalize(a.root,a.lake)).decode())
