"""C8 full vault importer. Raw bytes are connector exports, not HTTP wire bytes.
Immutable content-addressed objects, exact prior array digest checks, atomic manifest.
Parquet is a reproducible derived view, never the source of truth.
Single writer: use a separate output directory for concurrent processes.
"""
import argparse,json,pathlib,math,os,uuid
from collect import canon,sha,load,put
from dataset_v11 import parse,compact,project,import_exports,verify as verify_perp
from replay import ms,D
ROOT=pathlib.Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'specs/C8_vault_spec.json'

def expected(spec):
    return {(r['symbol'],r['kind']):r for r in spec['arrays']}

def inspect_export(b):
    x=parse(b)
    if not isinstance(x,dict) or not isinstance(x.get('symbol'),str):raise ValueError('missing symbol')
    return x['symbol'],{k:v for k,v in x.items() if k in ('klines','funding','spot','mark')}

def check_array(rows,e):
    if not isinstance(rows,list) or len(rows)!=e['rows'] or sha(compact(rows))!=e['sha256']:raise ValueError('array digest/count mismatch '+e['symbol']+' '+e['kind'])
    if e['kind'] in ('spot','mark','klines'):
        ts=[int(x[0]) for x in rows];start=ms(e['start']);end=ms(e['end'])
        if ts!=list(range(start,end+1,D)):raise ValueError('bar grid')
        for r in rows:
            if len(r)!=12 or int(r[6])!=int(r[0])+D-1:raise ValueError('bar shape')
            o,h,l,c=map(float,r[1:5]);q=float(r[7]);buy=float(r[10]);
            if not all(map(math.isfinite,(o,h,l,c,q,buy))) or not 0<l<=min(o,c)<=max(o,c)<=h or not 0<=buy<=q:raise ValueError('bar values')
    else:
        ts=[int(x['fundingTime']) for x in rows]
        if not ts or ts[0]<ms(e['start']) or ts[-1]>ms(e['end']) or any(b<=a or b-a>D/3+60000 for a,b in zip(ts,ts[1:])):raise ValueError('funding time')
        for r in rows:
            mark=r.get('markPrice');rate=float(r['fundingRate'])
            if r['symbol']!=e['symbol'] or not math.isfinite(rate):raise ValueError('funding schema')
            if mark in ('',None):
                if int(r['fundingTime'])>ms('2024-01-01'):raise ValueError('evaluation mark absent')
            elif not math.isfinite(float(mark)) or float(mark)<=0:raise ValueError('funding mark')
    return rows

def import_lake(input_dir,out,spec_path=DEFAULT,perp_manifest=ROOT/"registry/C7_page_manifest.json"):
    spec=load(spec_path);want=expected(spec);out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True);raw=out/'raw';raw.mkdir(exist_ok=True);mp=out/'manifest.json';cfg=sha(canon(spec));existing=load(mp) if mp.exists() else None
    if existing:
        verify_lake(out,spec_path);return existing
    records={};arrays={};exports={}
    for p in sorted(pathlib.Path(input_dir).iterdir()):
        if not p.is_file() or p.suffix.lower() not in ('.html','.json','.md','.txt'):continue
        b=p.read_bytes()
        try:s,kinds=inspect_export(b)
        except (ValueError,KeyError,UnicodeError):continue
        if not kinds:continue
        h=sha(b);name=h+'.raw';q=raw/name
        if q.exists() and q.read_bytes()!=b:raise ValueError('raw object conflict')
        for k,v in kinds.items():
            key=(s,k)
            if key not in want:continue
            check_array(v,want[key]);keyname=s+'/'+k
            if keyname in records:raise ValueError('duplicate array '+keyname)
            records[keyname]=dict(source_page=want[key]['page'],source_file=name,export_sha256=h,array_sha256=want[key]['sha256'],rows=len(v));arrays[keyname]=v
        if any((s,k) in want for k in kinds):
            if not q.exists():put(q,b)
            exports[name]=len(b)
    if set(records)!={s+'/'+k for s,k in want}:raise ValueError('missing arrays: '+str(sorted({s+'/'+k for s,k in want}-set(records))))
    # Freeze C7-compatible projection from the exact source arrays; all exports separately preserved above.
    stage=out/'_perp_exports';stage.mkdir(exist_ok=True)
    for s in spec['symbols']:
        q=stage/(s+'.json');v=compact({'symbol':s,'klines':arrays[s+'/klines'],'funding':arrays[s+'/funding']})
        if q.exists() and q.read_bytes()!=v:raise ValueError('staging conflict')
        if not q.exists():put(q,v)
    pm=import_exports(stage,out/'perp',perp_manifest)
    m=dict(spec_sha256=cfg,records=records,objects=exports,perp_dataset_id=pm['dataset_id'],source_dataset_id=spec['source_dataset_id'],authority=0,status='VERIFIED_FULL_CONNECTOR_EXPORTS_NOT_HTTP_WIRE',rows=sum(x['rows'] for x in records.values()))
    m['lake_id']=sha(canon(m));put(mp,canon(m));return verify_lake(out,spec_path)[1]

def verify_lake(out,spec_path=DEFAULT):
    out=pathlib.Path(out);spec=load(spec_path);want=expected(spec);m=load(out/'manifest.json');body=dict(m);ident=body.pop('lake_id')
    if sha(canon(body))!=ident or m['spec_sha256']!=sha(canon(spec)) or m['authority']!=0 or m['status']!='VERIFIED_FULL_CONNECTOR_EXPORTS_NOT_HTTP_WIRE':raise ValueError('lake identity')
    if set(m['records'])!={s+'/'+k for s,k in want}:raise ValueError('lake inventory')
    cache={};arrays={}
    for name,size in m['objects'].items():
        if pathlib.Path(name).name!=name or not name.endswith('.raw'):raise ValueError('object path')
        b=(out/'raw'/name).read_bytes()
        if sha(b)+'.raw'!=name or len(b)!=size:raise ValueError('raw tamper')
        cache[name]=inspect_export(b)
    for (s,k),e in want.items():
        r=m['records'][s+'/'+k];sym,v=cache[r['source_file']]
        if sym!=s or r['export_sha256']+'.raw'!=r['source_file'] or r['source_page']!=e['page'] or r['array_sha256']!=e['sha256'] or r['rows']!=e['rows']:raise ValueError('source lineage')
        arrays[s+'/'+k]=check_array(v[k],e)
    d,pm=verify_perp(out/'perp')
    if pm['dataset_id']!=m['perp_dataset_id'] or m['rows']!=sum(len(v) for v in arrays.values()):raise ValueError('perp or row identity')
    return arrays,m

def parquet_view(out,spec_path=DEFAULT):
    try:import pyarrow as pa;import pyarrow.parquet as pq
    except ImportError as e:raise RuntimeError('Install requirements_v12_optional.txt; raw verification remains available') from e
    out=pathlib.Path(out);arrays,m=verify_lake(out,spec_path);root=out/'parquet'/m['lake_id'];root.mkdir(parents=True,exist_ok=True);files={}
    for name,rows in arrays.items():
        symbol,kind=name.split('/');d=root/f'kind={kind}'/f'symbol={symbol}';d.mkdir(parents=True,exist_ok=True)
        # Exact connector decimal strings retained. One file per symbol/kind for this small panel.
        if kind=='funding':cols=dict(timestamp_ms=[int(r['fundingTime']) for r in rows],funding_rate=[str(r['fundingRate']) for r in rows],mark_price=[None if r.get('markPrice') in ('',None) else str(r['markPrice']) for r in rows],raw_json=[compact(r).decode() for r in rows])
        else:cols=dict(timestamp_ms=[int(r[0]) for r in rows],open=[str(r[1]) for r in rows],high=[str(r[2]) for r in rows],low=[str(r[3]) for r in rows],close=[str(r[4]) for r in rows],raw_json=[compact(r).decode() for r in rows])
        tab=pa.table(cols);p=d/'part-000.parquet';tmp=p.with_suffix('.tmp');pq.write_table(tab,tmp,compression='zstd');back=pq.read_table(tmp,partitioning=None)
        if not tab.equals(back):tmp.unlink();raise ValueError('Parquet roundtrip')
        if p.exists():
            if not pq.read_table(p,partitioning=None).equals(tab):tmp.unlink();raise ValueError('existing derived file differs')
            tmp.unlink()
        else:tmp.replace(p)
        files[str(p.relative_to(root))]=dict(sha256=sha(p.read_bytes()),rows=len(rows))
    manifest=dict(lake_id=m['lake_id'],files=files,authority=0,format='Parquet-derived-not-source');put(root/'manifest.json',canon(manifest));return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['import','verify','parquet']);p.add_argument('out');p.add_argument('--exports');a=p.parse_args()
    if a.command=='import':
        if not a.exports:p.error('--exports required')
        r=import_lake(a.exports,a.out)
    elif a.command=='verify':r=verify_lake(a.out)[1]
    else:r=parquet_view(a.out)
    print(json.dumps(r,indent=2))
