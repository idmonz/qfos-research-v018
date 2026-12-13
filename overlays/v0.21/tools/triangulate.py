"""Direct R2-to-aggregate size tests. No imputation of missing individual trades."""
from base21 import *
import compare as cmp,numpy as np,time
from collections import Counter
def run(a):
 cmp.setup(a);byday={}
 for day in ('2026-11-16','2026-11-23','2026-12-11'):
  epoch=(datetime.date.fromisoformat(day).toordinal()-719163)*cmp.DAY
  rows=[r for r in plan(a) if r['eligible'] and r['coverage']['last_event_ms']>=epoch and r['coverage']['first_event_ms']<epoch+cmp.DAY+60000]
  for r in rows:
   while not (a/'state'/('%04d.json'%r['i'])).exists():
    ck(not (a/'qa_done').exists(),'missing state');time.sleep(5)
  agg=np.concatenate(list(cmp.archive(a,day,2)));lo,hi,q=agg.T
  ck((lo[1:]>hi[:-1]).all(),'aggregate ordering')
  seen=np.zeros(len(lo),bool);allgood=seen.copy();diff=seen.copy()
  if day.startswith('2026-11'):
   arr=np.load(a/(day+'_diff.npy'));ix=lo.searchsorted(arr[:,0])
   ck(np.array_equal(agg[ix,:2],arr[:,:2]),'span lookup');diff[ix]=True
  totals=Counter()
  for r in rows:
   x=cmp.raw(a,r,load(a/'state'/('%04d.json'%r['i'])))
   x=x[(x[:,1]>=epoch)&(x[:,1]<epoch+cmp.DAY)]
   if not len(x):continue
   ids=x[:,0];ck((np.diff(ids)>0).all(),'trade ordering')
   l=lo.searchsorted(ids[0]);h=hi.searchsorted(ids[-1],side='right')
   if h<=l:continue
   k=slice(l,h);left=ids.searchsorted(lo[k]);right=ids.searchsorted(hi[k],side='right')
   cs=np.r_[0,x[:,3].cumsum()];delta=cs[right]-cs[left]-q[k]
   totals['cross_batch_duplicate_groups']+=int(seen[k].sum())
   seen[k]=True;allgood[k]|=delta==0;totals['market_rows']+=len(ids);totals['nonzero_difference_tests']+=int((delta!=0).sum())
  out=dict(totals,groups=len(lo),within_single_m3_batch=int(seen.sum()),equal_quantity=int(allgood.sum()),public_discrepancies=int(diff.sum()),public_discrepancies_covered=int((seen&diff).sum()),public_discrepancies_matching_m3=int((diff&allgood).sum()))
  print(day,out,flush=True);byday[day]=out;del agg,lo,hi,q
 save(H/'triangulation.json',byday)
if __name__=='__main__':run(Path(sys.argv[1]))
