"""Strict UTC day denominators. Build features without accessing outcomes; do not fit performance."""
from base21 import *
import numpy as np,engine as e,clocks,zlib,csv
from collections import defaultdict,Counter
from functools import lru_cache
DAY=86400
def iso(day):return datetime.date.fromordinal(719163+day).isoformat()
def tile(a,r):
 b=e.path(a,r,'grid').read_bytes();ck(digest(b)==r['grid_hash'],'grid')
 g=np.frombuffer(zlib.decompress(b),'<i8').reshape(-1,24)
 fl=np.zeros(len(g),'u1')
 if any(clocks.counts(r)):
  v=(a/'clocks'/('%04d.bin'%r['i'])).read_bytes();ck(len(v)==3700,'clock length')
  fl=np.frombuffer(v,'u1')[:len(g)]
  for j,c in enumerate(clocks.counts(r)):ck(bool((fl&(1<<j)).any())==bool(c),'clock bits')
 return g,fl
def merge(a,rows,start,end):
 n=end-start;g=np.zeros((n,24),np.int64);flag=np.zeros(n,'u1');chain=np.full(n,-1,np.int64)
 for r in rows:
  x,f=tile(a,r);ref=r['ref'];ids=np.flatnonzero(x[:,0]);ii=ref+ids-start
  mask=(ii>=0)&(ii<n);ii=ii[mask];k=ids[mask]
  flag[ii]|=f[k]
  if r.get('quarantine'):flag[ii]|=128
  conflict=ii[(chain[ii]>=0)&(chain[ii]!=r['root'])]
  flag[conflict]|=64
  if r['root']==r['i'] and len(ids) and start<=ref+ids[0]<end:flag[ref+ids[0]-start]|=128
  chain[ii]=r['root']
  g[ii,0]=np.maximum(g[ii,0],x[k,0]);g[ii,1:13]+=x[k,1:13];g[ii,18:22]+=x[k,18:22]
  depth=x[k,2]>0;dst=ii[depth];src=k[depth]
  g[dst,13:18]=x[src,13:18];g[dst,13:15]*=100//r.get('price_scale',10);g[dst,22:24]=x[src,22:24]
 return g,chain,flag
def masks(g,chain,flag,t):
 ck(np.all(np.diff(t)==1),'grid hole')
 ok=g[:,2]>0
 ck((g[:,0][g[:,0]>0]//1000==t[g[:,0]>0]-1).all(),'future receive')
 age=1000*t-g[:,17]
 ck((age[ok]>0).all(),'future depth')
 good=ok&(age<=1000)&(flag==0)&(g[:,6]==0)
 reset=np.r_[True,np.diff(chain)!=0]
 same=good&~reset
 # t is the decision endpoint. Need 61 observed states for 60 lagged returns.
 run=np.arange(len(t))-np.maximum.accumulate(np.where(~same,np.arange(len(t)),-1))
 decision=run>=61
 paired=decision&np.r_[same[1:],False]
 return good,decision,paired
def features(g):
 # Quantities in mBTC. Each vector depends only on the same or earlier bins.
 depth=g[:,15:17].sum(1);mid=(g[:,13]+g[:,14])*.005
 ret=np.diff(np.log(np.maximum(mid,1)),prepend=0.)
 s=np.cumsum(ret**2);vol=np.zeros(len(g));vol[60:]=np.sqrt(np.maximum(0,(s[60:]-s[:-60])/60))
 control=np.c_[np.log(np.maximum(depth,1)),.01*(g[:,14]-g[:,13]),(g[:,15]-g[:,16])/np.maximum(depth,1),vol,np.log1p(g[:,1]+g[:,2])]
 # replenishment/depletion describes displayed top-20 changes, not inferred cancellations.
 group=[g[:,8:9],g[:,8:12],g[:,18:22],g[:,3:4]]
 return control,group
def run(a):
 by=defaultdict(list);plan0=plan(a);rows=[]
 for x in plan0:
  if not x['eligible']:continue
  r=load(e.path(a,x,'json'));rows.append(r)
  for d in range(r['ref']//DAY-1,(r['ref']+3700)//DAY+2):by[d].append(r)
 start=min(r['ref'] for r in rows)//DAY;end=max(r['stats'][7] for r in rows)//(1000*DAY)
 summary=[];weeks=defaultdict(list)
 for d in range(start,end+1):
  # day d covers decisions at 00:00:00 .. 23:59:59. Also count raw bins within that UTC day.
  left=d*DAY-64;right=(d+1)*DAY+1
  g,c,f=merge(a,[r for r in by[d] if r['ref']+3700>left and r['ref']<right],left,right)
  t=np.arange(left+1,right+1);s=slice(63,63+DAY);raw=slice(64,64+DAY)
  good,dec,pair=masks(g,c,f,t)
  X,G=features(g);ck(all(np.isfinite(x[dec]).all() for x in [X,*G]),'finite')
  n=int(pair[s].sum());b=g[raw];m=f[raw];yes=b[:,0]>0
  record=dict(day=iso(d),denominator=DAY,observed=int(yes.sum()),minutes=int(yes.reshape(-1,60).any(1).sum()),full_minutes=int(yes.reshape(-1,60).all(1).sum()),depth_seconds=int((b[:,2]>0).sum()),trades=int(b[:,1].sum()),depth=int(b[:,2].sum()),extra_class_seconds=int((b[:,6]>0).sum()),clock_or_gap=int(((m&63)>0).sum()),root_conflict=int(((m&64)>0).sum()),good=int(good[s].sum()),decision=int(dec[s].sum()),paired=n,missing_label=int(dec[s].sum())-n,day_ok=int(n>=.8*DAY),feature_sha256=digest(np.column_stack([t[s],X[s],*[z[s] for z in G]])[dec[s]].astype('<f8').tobytes()))
  summary.append(record);weeks[d-(d+3)%7].append(record)
 totals={k:sum(r[k] for r in summary) for k in summary[0] if k not in ('day','feature_sha256')}
 ck(totals['trades']+totals['depth']==sum(sum(r['stats'][2:4]) for r in rows),'grid vs source')
 eligible=[iso(k) for k,v in weeks.items() if len(v)==7 and all(z['day_ok'] for z in v)]
 with (P/'calendar.csv').open('w',newline='') as fp:
  w=csv.DictWriter(fp,fieldnames=summary[0]);w.writeheader();w.writerows(summary)
 result=dict(**totals,start=iso(start),end=iso(end),days=len(summary),complete_calendar_weeks=sum(len(x)==7 for x in weeks.values()),qualified_weeks=eligible,available_fraction=totals['paired']/totals['denominator'],missing_fraction=1-totals['paired']/totals['denominator'],inference='INACTIVE',historical_fits=0,labels_scored=0)
 save(H/'calendar.json',result);print(result)
if __name__=='__main__':run(Path(sys.argv[1]))
