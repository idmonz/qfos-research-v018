"""Offline page-export importer: verify exact connector arrays, preserve export bytes.
No network, credentials or live authority. An export is not original HTTP wire bytes.
"""
import argparse,json,re,pathlib,math
from collect import canon,sha,put,load
from replay import ms,D
ROOT=pathlib.Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'registry/C7_page_manifest.json'
def compact(x):return json.dumps(x,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()
def fnv(x):
    h=2166136261
    for c in compact(x):h=((h^c)*16777619)&0xffffffff
    return f'{h:08x}'
def parse(b):
    s=b.decode('utf-8-sig')
    if '<script id="qfos-raw" type="application/json">' in s:
        return json.loads(s.split('<script id="qfos-raw" type="application/json">',1)[1].split('</script>',1)[0])
    try:return json.loads(s)
    except json.JSONDecodeError:pass
    blocks=[json.loads(x) for x in re.findall(r'```json\s*\n([\s\S]*?)\n```',s)]
    if not blocks:raise ValueError('no raw JSON export')
    kinds={};symbols=set()
    for x in blocks:
        if not all(k in x for k in ('symbol','kind','offset','rows')):continue
        symbols.add(x['symbol']);kinds.setdefault(x['kind'],[]).append(x)
    if len(symbols)!=1:raise ValueError('mixed/missing symbol')
    out={'symbol':symbols.pop()}
    for k,parts in kinds.items():
        a=[]
        for p in sorted(parts,key=lambda x:x['offset']):
            if p['offset']!=len(a):raise ValueError('chunk gap/overlap')
            a+=p['rows']
        out[k]=a
    return out
def project(raw,entry,config):
    s=entry['symbol']; S,E,J=map(ms,[config['start'],config['end'],config['evaluation_start']]);k=raw['klines'];f=raw['funding']
    if raw['symbol']!=s:raise ValueError('symbol mismatch')
    if [sha(compact(k)),sha(compact(f))]!=entry['sha256']:raise ValueError('array SHA mismatch '+s)
    if [fnv(k),fnv(f)]!=entry['fnv']:raise ValueError('array FNV mismatch '+s)
    if len(k)!=entry['bars'] or len(f)!=entry['funding']:raise ValueError('record count')
    if [int(r[0]) for r in k]!=list(range(S,E+1,D)):raise ValueError('daily grid')
    out=[]
    for r in k:
        if len(r)!=12 or int(r[6])!=int(r[0])+D-1:raise ValueError('bar schema')
        o,h,l,c,qv,tv=map(float,[r[1],r[2],r[3],r[4],r[7],r[10]])
        if not all(map(math.isfinite,(o,h,l,c,qv,tv))) or not 0<l<=min(o,c)<=max(o,c)<=h or not 0<=tv<=qv:raise ValueError('bar bounds')
        out.append([int(r[0]),o,h,l,c,qv,tv])
    funds=[];last=None;missing=0
    for r in f:
        t=int(r['fundingTime']);rate=float(r['fundingRate']);mark=None if r.get('markPrice') in ('',None) else float(r['markPrice'])
        if r['symbol']!=s or not S<=t<=E or not math.isfinite(rate) or (last is not None and not 0<t-last<=D/3+60000):raise ValueError('funding time/schema')
        if mark is None:
            missing+=1
            if t>J:raise ValueError('evaluation settlement mark missing')
        elif not math.isfinite(mark) or mark<=0:raise ValueError('invalid mark')
        funds.append([t,rate,mark]);last=t
    if not funds or funds[0][0]>S+D/3+60000 or funds[-1][0]<E-D/3-60000:raise ValueError('funding boundary')
    return {'perp':out,'f':funds},missing

def import_exports(input_dir,output,manifest=DEFAULT):
    cfg=load(manifest);out=pathlib.Path(output);out.mkdir(parents=True,exist_ok=True);(out/'raw').mkdir(exist_ok=True)
    mp=out/'manifest.json'; cfg_hash=sha(canon(cfg)); old=load(mp) if mp.exists() else None
    if old and old['config_sha256']!=cfg_hash:raise ValueError('different config')
    records={};data={};sources={}
    # fail closed if an already committed local raw file changes
    if old:
        for s,r in old['records'].items():
            p=out/'raw'/r['file'];b=p.read_bytes()
            if sha(b)!=r['export_sha256']:raise ValueError('local raw tamper '+s)
    for p in sorted(pathlib.Path(input_dir).iterdir()):
        if p.suffix.lower() not in ('.json','.html','.md','.txt'):continue
        b=p.read_bytes()
        try:r=parse(b)
        except (ValueError,KeyError):continue
        if isinstance(r,dict) and r.get('symbol') in [x['symbol'] for x in cfg['assets']] and 'klines' in r:
            if r['symbol'] in sources:raise ValueError('duplicate export '+r['symbol'])
            sources[r['symbol']]=(b,r)
    for e in cfg['assets']:
        s=e['symbol']
        if s in sources:b,r=sources[s]
        elif old and s in old['records']:b=(out/'raw'/old['records'][s]['file']).read_bytes();r=parse(b)
        else:raise ValueError('missing export '+s)
        d,missing=project(r,e,cfg);h=sha(b);name=h+'.raw';p=out/'raw'/name
        if p.exists() and sha(p.read_bytes())!=h:raise ValueError('content addressed raw mismatch')
        if not p.exists():put(p,b)
        records[s]=dict(file=name,export_sha256=h,missing_warmup=missing,source_page=e['page_id'],array_sha256=e['sha256']);data[s]=d
    projection=canon(data);m=dict(config_sha256=cfg_hash,config=cfg,records=records,projection_sha256=sha(projection),authority=0,status='VERIFIED_CONNECTOR_PROJECTION_NOT_PROMOTED')
    m['dataset_id']=sha(canon(m));put(out/'projection.json',projection);put(mp,canon(m));return m

def verify(root):
    root=pathlib.Path(root);m=load(root/'manifest.json');ident=m.pop('dataset_id')
    if sha(canon(m))!=ident or m['status']!='VERIFIED_CONNECTOR_PROJECTION_NOT_PROMOTED' or m['authority']!=0:raise ValueError('manifest integrity')
    if sha(canon(m['config']))!=m['config_sha256']:raise ValueError('config integrity')
    data={}
    for e in m['config']['assets']:
        s=e['symbol'];r=m['records'][s];p=root/'raw'/r['file'];b=p.read_bytes()
        if sha(b)!=r['export_sha256'] or r['file']!=sha(b)+'.raw':raise ValueError('raw integrity')
        data[s]=project(parse(b),e,m['config'])[0]
    if canon(data)!=(root/'projection.json').read_bytes() or sha(canon(data))!=m['projection_sha256']:raise ValueError('projection integrity')
    m['dataset_id']=ident;return data,m
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('input_dir');p.add_argument('output');p.add_argument('--manifest',default=DEFAULT);a=p.parse_args();print(json.dumps(import_exports(a.input_dir,a.output,a.manifest),indent=2))
