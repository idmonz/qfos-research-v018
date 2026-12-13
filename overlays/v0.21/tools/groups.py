"""Independent UTC archive consistency. Does not infer unobserved M3 coverage."""
from base21 import *
import compare as cmp,numpy as np,time
def check(a,dt):
 v=cmp.prepare(a,dt)
 try:
  cs=np.empty(len(v)+1,dtype=np.int64);cs[0]=0;np.cumsum(v[:,3],out=cs[1:])
  counts=np.zeros(6,np.int64);last=0
  for x in cmp.archive(a,dt,2):
   lo,hi,q=x.T
   i=np.searchsorted(v[:,0],lo);j=np.searchsorted(v[:,0],hi,side='right')
   cover=(lo>=v[0,0])&(hi<=v[-1,0])
   ok=cover&(cs[j]-cs[i]==q)
   overlap=(lo<=np.r_[last,hi[:-1]])
   counts+=[len(q),cover.sum(),ok.sum(),overlap.sum(),q.sum(),(j-i).sum()]
   last=hi[-1]
  return dict(day=dt,trades=len(v),trade_mBTC=int(cs[-1]),**dict(zip(['groups','within_day','size_equal','overlapping','agg_mBTC','members'],map(int,counts))))
 finally:v._mmap.close()
def run(a):
 cmp.setup(a);dest=a/'groups';dest.mkdir(exist_ok=True)
 while True:
  done=(a/'vision_done').exists()
  for f in sorted((a/'vision/aggTrades').glob('*.zip')):
   g=dest/(f.stem+'.json')
   if not g.exists() and (a/'vision/trades'/f.name).exists():
    save(g,check(a,f.stem))
  if done:break
  time.sleep(10)
if __name__=='__main__':run(Path(sys.argv[1]))
