"""Independent CSV parser and fixed-point sum for all within-day size exceptions, no retuning."""
from base21 import *
import pandas as pd,numpy as np
def run(a):
 results=[]
 for day in ('2026-11-16','2026-11-23'):
  def read(k,cols):
   return pd.read_csv(a/'vision'/k/(day+'.zip'),usecols=cols,compression='zip',engine='c')
  v=read('trades',['id','qty','time']);g=read('aggTrades',['quantity','first_trade_id','last_trade_id','transact_time'])
  id=v.id.values;lo=g.first_trade_id.values;hi=g.last_trade_id.values
  left=id.searchsorted(lo);right=id.searchsorted(hi,side='right');ok=(lo>=id[0])&(hi<=id[-1])
  cs=np.r_[0,np.rint(v.qty.values*1000).astype('i8').cumsum()]
  diff=np.rint(g.quantity.values*1000).astype('i8')-(cs[right]-cs[left])
  bad=(diff!=0)&ok;ix=np.flatnonzero(bad)
  holes=bad&((right-left)<(hi-lo+1))
  out=dict(day=day,quantity_mismatch=int(bad.sum()),surplus_groups=int((diff[bad]>0).sum()),missing_trade_id_inside_span=int(holes.sum()),no_public_member=int((bad&(left==right)).sum()),public_count_if_single_id=int((bad&(lo==hi)).sum()),mBTC_net_difference=int(diff[bad].sum()),min_time_ms=int(g.transact_time.values[ix].min()),max_time_ms=int(g.transact_time.values[ix].max()),mismatched_intervals_sha256=digest(np.c_[lo[bad],hi[bad],diff[bad]].astype('<i8').tobytes()))
  rec=load(a/'groups'/(day+'.json'));ck(out['quantity_mismatch']==rec['within_day']-rec['size_equal'],'independent reader')
  print(out,flush=True);results.append(out);np.save(a/(day+'_diff.npy'),np.c_[lo[bad],hi[bad],diff[bad]])
  del v,g,id,lo,hi,cs
 save(H/'divergence.json',results)
if __name__=='__main__':run(Path(sys.argv[1]))
