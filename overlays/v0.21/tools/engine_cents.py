"""Streaming replay from hash-checked immutable local objects. Atomic per-batch state with predecessor binding."""
from base21 import *
import numpy as np, ctypes as ct, time, csv, argparse, tempfile, collections, threading
from isal import igzip, isal_zlib
from concurrent.futures import ThreadPoolExecutor
I=ct.c_int64;V=ct.c_void_p;C=ct.c_char_p
def setup(a):
 global lib,engine,legacy
 import engine as v1
 v1.setup(a);legacy=v1.engine
 engine=digest(canon([sha(P/'tools/cents.c'),sha(P/'tools/engine_cents.py'),sha(a/'cents.dll'),sha(a/'pin.json')]))
 lib=ct.CDLL(str(a/'cents.dll'))
 for key,types,ret in [('make',[C,C,I,I,I],V),('feed',[V,C,I],ct.c_int),('get',[V,ct.c_int],ct.POINTER(I)),('release',[V],None),('pack',[V,V,ct.c_int],ct.c_int),('restore',[V,V,V,ct.c_int],ct.c_int)]:
  x=getattr(lib,key);x.argtypes=types;x.restype=ret
def percentile(hist):
 cs=hist.cumsum();n=int(cs[-1]);ck(n>0,'empty latency')
 return [int(np.searchsorted(cs,(n*q+99)//100)) for q in [50,95,99]]
def path(a,r,ext):return a/'state'/('%04d.'%r['i']+ext)
def snapms(f):
 with igzip.open(f,'rb') as g:
  for line in g:
   if b'"depth_snapshot"' in line:
    x=json.loads(line);ck(x['symbol']=='BTCUSDT' and x['type']=='depth_snapshot','snapshot')
    return int(datetime.datetime.fromisoformat(x['retrieved_at_utc']).timestamp()*1000)
 raise ValueError('no snapshot')
def atomic(f,content):
 tmp=f.with_suffix('.partial');tmp.write_bytes(content);os.replace(tmp,f);return digest(content)
def replay(a,r,prev):
 i=r['i'];f=batch(a,i);x=r['ident'];seg=r['segment'];cov=r['coverage']
 ck(f.stat().st_size==r['bytes'] and sha(f)==x['batch_sha256'],'source integrity')
 root=r['root']==i;ck(root==(prev is None),'root')
 ids={k:x[k] for k in ('bootstrap_id','collector_incarnation_id')} if x['bootstrap_id'] else {}
 body=canon(ids)[1:-1];head=b'{'+body+(b',' if body else b'');tail=b','+body if body else b''
 ref=cov['first_received_ms']//1000
 snap=snapms(f) if root else 0
 obj=lib.make(head,tail,seg['segment_id'],ref,snap);ck(obj,'native memory')
 def arr(n,size):return np.ctypeslib.as_array(lib.get(obj,n),shape=(size,))
 try:
  if prev:
   b=path(a,prev,'book').read_bytes();ck(digest(b)==prev['book_hash'],'checkpoint integrity')
   state=np.frombuffer(isal_zlib.decompress(b),dtype='<i8')
   if prev.get('price_scale',10)==10:
    state=state.copy();state[8::2]*=10
   ck(state[0]==seg['first_depth_pu'] and not lib.restore(obj,state.ctypes.data,state.ctypes.data+64,len(state)-8),'restore')
  with igzip.open(f,'rb') as g:
   tail=b''
   while True:
    piece=g.read(2**20)
    if not piece:break
    buf=tail+piece;end=buf.rfind(b'\n')+1
    ck(len(buf)<2**24,'line limit');tail=buf[end:]
    if not end:continue
    code=lib.feed(obj,buf[:end]+b'\0'*1024,end)
    if code:raise ValueError('schema/book line '+str(code)+' record '+str(arr(0,48)[0]))
   ck(not tail,'truncated line')
  c=arr(0,48).tolist();hist=arr(2,200004).reshape(2,-1)
  names=['total_records','snapshot_count','depth_events','raw_trade_events','first_event_ms','last_event_ms','first_received_ms','last_received_ms','first_depth_U','first_depth_u','first_depth_pu','last_depth_u']
  for j,k in enumerate(names):
   if r['schema'].endswith('/v2') and k in names[8:12]:continue
   ck(c[j]==(cov if k in cov else seg)[k],'manifest '+k)
  ck(c[23]==seg.get('first_depth_received_ms',c[23]) and c[26]==(seg['bootstrap_last_update_id'] or 0),'bridge')
  ck(c[0]==sum(c[1:4]) and c[3]==sum(c[12:16]) and not cov['sequence_gap_markers'] and not cov['unknown_records'] and not cov['agg_trade_events'],'type closure')
  grid=arr(1,3700*24).reshape(-1,24);grid=grid[:1+int(grid[:,0].max()//1000)-ref]
  ck(grid[:,1].sum()==c[3] and grid[:,2].sum()==c[2] and grid[:,7].sum()==c[27],'grid')
  idx=np.flatnonzero(grid[:,0]>0)
  minutes=np.unique((idx+ref)//60)
  cap=2**18
  while True:
   state=np.empty(8+cap,dtype='<i8');state[:8]=arr(3,8);n=lib.pack(obj,state.ctypes.data+64,cap)
   if n>=0:break
   cap*=2;ck(cap<=2**25,'checkpoint size')
  bh=atomic(path(a,r,'book'),isal_zlib.compress(state[:n+8].tobytes(),1))
  gh=atomic(path(a,r,'grid'),isal_zlib.compress(grid.tobytes(),1))
  info=dict(i=i,price_scale=100,engine=engine,ref=ref,root=r['root'],raw=x['batch_sha256'],parent=prev['book_hash'] if prev else None,book_hash=bh,grid_hash=gh,levels=n//2,observed_minutes=len(minutes),missing_whole_seconds=int((grid[:,0]==0).sum()),trade_lag=percentile(hist[0]),depth_lag=percentile(hist[1]),stats=c[:29],status='QA_FLAGS' if any(c[j] for j in (14,15,16,17,18,19,20)) else 'PASS')
  save(path(a,r,'json'),info);return info
 finally:lib.release(obj)
def cached(a,r,prev):
 fp=path(a,r,'json')
 if not fp.exists():return None
 old=load(fp);ck(old['engine']==(engine if old.get('price_scale')==100 else legacy) and old['raw']==r['ident']['batch_sha256'] and old['parent']==(prev['book_hash'] if prev else None),'receipt lineage')
 for ext in ['book','grid']:ck(sha(path(a,r,ext))==old[ext+'_hash'],'corrupt '+ext)
 return old
def chain(a,rows,limit=None):
 prev=None;ran=0
 for r in rows:
  if not batch(a,r['i']).is_file():break
  try:
   old=cached(a,r,prev)
   if old:prev=old;continue
   if limit is not None and ran>=limit:break
   prev=replay(a,r,prev);ran+=1
   log(a/'replay.jsonl',dict(i=r['i'],status=prev['status'],engine=engine))
  except Exception as e:
   log(a/'replay.jsonl',dict(i=r['i'],status='FAILED',reason=str(e)[:180],engine=engine));break
 return ran
def main(a,workers,follow,until):
 setup(a);(a/'state').mkdir(exist_ok=True)
 chains=collections.defaultdict(list)
 for r in plan(a):
  if r['eligible'] and r['root']>=2314:chains[r['root']].append(r)
 with ThreadPoolExecutor(max_workers=workers) as pool:
  while True:
   pending=[]
   for rows in chains.values():
    if any(not path(a,r,'json').exists() and batch(a,r['i']).exists() for r in rows):pending.append(rows)
   n=sum(pool.map(lambda rows:chain(a,rows,until),pending))
   if not follow or (a/'pause_cents').exists():break
   if not n:
    if len(list((a/'raw').glob('*.gz')))>=2964 or (a/'transfer_done').exists():break
    time.sleep(10)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('a',type=Path);p.add_argument('--workers',type=int,default=2);p.add_argument('--follow',action='store_true');p.add_argument('--until',type=int);main(**vars(p.parse_args()))
