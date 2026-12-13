"""Join missing public trade IDs to public aggregates spanning one or multiple consecutive R2 objects."""
from base21 import *
import numpy as np,compare as cmp
def run(a):
 rows=plan(a);cmp.setup(a);res={}
 for day,indices in [('2026-11-16',[2218,2219]),('2026-11-23',list(range(2391,2398)))]:
  v=cmp.prepare(a,day);lo,hi,diff=np.load(a/(day+'_diff.npy')).T
  parts=[]
  for i in indices:
   x=cmp.raw(a,rows[i],load(a/'state'/f'{i:04d}.json'))
   ck(digest(x.tobytes())==load(a/'archive_check'/f'{i:04d}.json')['source'],'original join')
   utc_day=datetime.date.fromisoformat(day).toordinal()-719163
   x=x[x[:,1]//cmp.DAY==utc_day]
   ids=x[:,0];j=v[:,0].searchsorted(ids);missing=(j>=len(v))|(ids!=v[np.minimum(j,len(v)-1),0])
   parts.append(x[missing][:,[0,3]])
  v._mmap.close()
  q=np.concatenate(parts);ids=q[:,0];ck((np.diff(ids)>0).all(),'ordering')
  j=hi.searchsorted(ids);inside=j<len(lo);inside[inside]&=lo[j[inside]]<=ids[inside]
  sums=np.zeros(len(lo),'i8');np.add.at(sums,j[inside],q[inside,1])
  res[day]=dict(ids=len(ids),mapped=int(inside.sum()),missing_mBTC=int(q[:,1].sum()),groups=len(lo),exact_delta=int((sums==diff).sum()),residual_mBTC=int(np.abs(sums-diff).sum()),id_qty_hash=digest(q.tobytes()))
  print(res[day],flush=True)
 save(H/'reconcile.json',res)
if __name__=='__main__':run(Path(sys.argv[1]))
