"""Restart sealed inputs in separate temporary directories. Negative tests only mutate disposable copies."""
from base21 import *
import engine as e,numpy as np,zlib,tempfile,shutil,subprocess
def resume(a,tmp):
 e.setup(a);rows=plan(a);prev=e.cached(tmp,rows[13],None);ck(prev is not None,'receipt');e.replay(tmp,rows[14],prev)
def restart(a):
 e.setup(a);rows=plan(a)
 with tempfile.TemporaryDirectory(dir=a) as td:
  tmp=Path(td);(tmp/'raw').mkdir();(tmp/'state').mkdir()
  for i in [13,14]:shutil.copyfile(batch(a,i),batch(tmp,i))
  e.replay(tmp,rows[13],None)
  (tmp/'state/0014.partial').write_bytes(b'incomplete')
  subprocess.run([sys.executable,'-B',__file__,str(a),'--child',str(tmp)],check=True)
  for i in [13,14]:
   for ext in ['book','grid','json']:ck(sha(e.path(tmp,rows[i],ext))==sha(e.path(a,rows[i],ext)),'restart mismatch')
  rejected=[]
  for name in ['book','grid','raw','parent']:
   f=batch(tmp,14) if name=='raw' else e.path(tmp,rows[13],'json' if name=='parent' else name)
   orig=f.read_bytes()
   if name=='parent':save(f,dict(load(f),parent='0'*64))
   else:f.write_bytes(orig[:-2])
   try:
    v=e.cached(tmp,rows[13],None);e.replay(tmp,rows[14],v)
   except ValueError:rejected.append(name)
   finally:f.write_bytes(orig)
   ck(name in rejected,'fail closed')
  return dict(restarted_process=True,real_batches=[13,14],files_identical=6,rejected=rejected,engine=e.engine)
def independent(a,d):
 import pandas as pd
 from decimal import Decimal
 tests=[];timeline={};prev=None
 for j in range(4):
  i=1920+j;v=load(a/'state'/f'{i:04d}.json')
  g=np.frombuffer(zlib.decompress((a/'state'/f'{i:04d}.grid').read_bytes()),'<i8').reshape(-1,24)
  dep=pd.read_parquet(d/f'batch={j}/depth.parquet');tr=pd.read_parquet(d/f'batch={j}/trades.parquet')
  ref=v['ref'];n=len(g)
  def sec(t):return t.av.values//1000-ref
  def sums(t,y=None):return np.bincount(sec(t),weights=y,minlength=n)
  def match(x,y,why):ck(np.array_equal(x,y),f'{i} mismatch {why}')
  pos=tr[tr.cls=='MARKET']
  for k,arr in [(1,sums(tr)),(2,sums(dep)),(3,sums(pos,np.where(pos.maker,-pos.q,pos.q))),(4,sums(pos)),(7,sums(pos,pos.q))]:match(g[:,k],arr,k)
  last=dep.groupby(sec(dep)).last()
  for k,col in [(13,'bid'),(14,'ask'),(15,'b20'),(16,'a20'),(17,'av'),(22,'b1'),(23,'a1')]:
   match(g[last.index,k]*(10 if k in (13,14) else 1),last[col].values,col)
  den=np.r_[prev or 1,(dep.b1+dep.a1).values[:-1]]
  prev=int(dep.b1.iloc[-1]+dep.a1.iloc[-1]);mask=np.arange(n)>=(sec(dep)[0]+1 if j==0 else 0)
  # Q20 starts with zero OFI. Q21 measures snapshot to first event. Exclude just that second.
  for k,col in [(8,'ofiN'),(9,'f5'),(10,'f10'),(11,'f20')]:
   match(g[mask,k],sums(dep,np.rint(dep[col].values*den))[mask],col)
  ck((abs(g[mask,12]/1e9-sums(dep,dep.ofiN)[mask])<=g[mask,2]*1e-9+1e-10).all(),'normalized flow')
  for t in last.index:timeline[ref+t]=g[t]
  tests.append(dict(batch=i,trades=len(tr),depth=len(dep),market=len(pos),seconds=n,flow_seconds=int(mask.sum()),source_hashes=[sha(d/f'batch={j}/{k}.parquet') for k in ('depth','trades')]))
 t=np.array(sorted(timeline));minutes=0
 for f in sorted((d/'rebuilt').glob('M3_STATE_1M.*.json')):
  for row in load(f)['rows']:
   idx=t.searchsorted(row['interval_end_ms']//1000)-1;ck(idx>=0,'start')
   g=timeline[t[idx]]
   ck(g[13]+g[14]==Decimal(row['midprice'])*20,'mid')
   for k,n,side in [(15,20,'bid'),(16,20,'ask'),(22,1,'bid'),(23,1,'ask')]:
    ck(Decimal(row['depth_bid_ask_1_5_10_20'][str(n)][side])*1000==int(g[k]),'minute size')
   minutes+=1
 ck(minutes==239,'minutes')
 return dict(against_Q20_integer_parquet=tests,against_Q19_decimal_minutes=minutes,decimal_equalities=minutes*5,first_root_second_excluded_from_flow_only=True)
if __name__=='__main__':
 a=Path(sys.argv[1])
 if sys.argv[2]=='--child':resume(a,Path(sys.argv[3]))
 else:
  r=restart(a);print(r,flush=True);save(H/'restart.json',r)
  q=independent(a,Path(sys.argv[2]));save(H/'comparison.json',q);print(q['decimal_equalities'])
