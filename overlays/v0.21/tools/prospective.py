"""Inactive research primitives. No signals, protected labels or orders. Paired state losses only."""
from base21 import *
from statistics import NormalDist
import numpy as np,math
N=NormalDist()
def power(effect=.15,bets=None,m=6):
 ck(effect>0 and m>0 and (bets is None or bets>0),'design parameters')
 z=N.inv_cdf(1-.05/m);k=z+N.inv_cdf(.8)
 return dict(effect=effect,family=m,alpha=.05/m,required=math.ceil((k/effect)**2),n_eff=bets,achieved=N.cdf(effect*math.sqrt(bets)-z) if bets else None,mde=k/math.sqrt(bets) if bets else None,reason=None if bets else 'no verified independent closed bets')
def anchor(q,opening,nav,eq,S,fee,reliability):
 from optimizer import solve
 ck(nav>0 and np.all(opening>0) and np.isfinite(q).all(),'pretrade')
 actual=q*opening/nav
 w,diag=solve(actual,eq,S,fee,reliability)
 # Self-financing opening, unit NAV. Terminal close accounted separately by parent backtester.
 after=1.
 for _ in range(80):
  new=1-fee*np.abs(w*after-actual).sum()
  if abs(new-after)<1e-14:break
  after=new
 ck(after>0 and abs(after+fee*np.abs(w*after-actual).sum()-1)<1e-12,'fixed point')
 return actual,w,1-after,diag
def fold(t,available,label_time,start,mask):
 # t, availability and label time in UTC seconds. Exact next-state endpoint.
 ck(np.all(np.diff(t)==1) and start%604800==345600,'calendar or Monday')
 ck(start>=t[0]+28*86400,'warmup')
 ck(np.all(available[mask]<t[mask]) and np.all(label_time[mask]==t[mask]+1),'future data')
 train=mask&(label_time<start-1);test=mask&(t>=start)&(t<start+604800)
 ck(train.any() and test.any() and t[-1]>=start+604799,'partial split')
 return train,test
def fit(x,y,train,test):
 ck(not np.any(train&test) and np.isfinite(x[train|test]).all() and np.isfinite(y[train]).all(),'input')
 z=x[train];mu=z.mean(0);sd=z.std(0);sd[sd==0]=1
 z=(z-mu)/sd;intercept=y[train].mean()
 coef=np.linalg.solve(z.T@z+.01*np.eye(z.shape[1]),z.T@(y[train]-intercept))
 return intercept+(x[test]-mu)/sd@coef
def placebos(x,t,train,available):
 # Within-training-day circular shifts by whole minutes; no data moved into held-out rows.
 ck((np.diff(t)==1).all(),'calendar')
 shuffled=x.copy();lag=np.full_like(x,np.nan,dtype=float)
 seed=np.random.default_rng(20261212)
 for day in np.unique(t[train]//86400):
  ix=np.flatnonzero((t//86400==day)&train)
  delta=int(seed.integers(1,1440))*60
  j=day*86400+(t[ix]+delta)%86400-t[0]
  valid=(j>=0)&(j<len(t));dest=ix[valid];src=j[valid]
  shuffled[ix]=np.nan;ok=train[src]&available[src];shuffled[dest[ok]]=x[src[ok]]
 k=np.flatnonzero(available[:-86400])+86400;lag[k]=x[k-86400]
 common=available&np.isfinite(lag).all(1)&np.isfinite(shuffled).all(1)
 return shuffled,lag,common
def week(day_seconds,base,alt,eligible):
 ck(len(base)==604800 and alt.shape==(604800,4) and day_seconds[0]%604800==345600 and np.all(np.diff(day_seconds)==1),'full week')
 ck(eligible.dtype==bool and eligible.shape==base.shape,'shared mask')
 ck(np.all(eligible.reshape(7,-1).mean(1)>=.8),'daily coverage')
 b=base[eligible];m=alt[eligible]
 ck(np.isfinite(b).all() and np.isfinite(m).all() and np.min(b)>=0 and m.min()>=0 and b.mean()>0,'paired MSE')
 return (b[:,None]-m).mean(0)/b.mean()
def holm(p):
 order=p.argsort();a=np.empty_like(p);a[order]=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(len(p),0,-1)));return a
def diagnostic(mondays,gain,draws=19999):
 # Deliberately block a gappy calendar. No compression and no joining separated weeks.
 ck(len(mondays)>=12 and gain.shape==(len(mondays),4) and np.isfinite(gain).all(),'support')
 ck((mondays%604800==345600).all() and (np.diff(mondays)==604800).all(),'noncontiguous')
 rng=np.random.default_rng(20261212);n=len(gain);mu=gain.mean(0);out={}
 for length in [1,2,4]:
  # Non-circular moving blocks. Center on the exact bootstrap expectation at the null.
  starts=rng.integers(0,n-length+1,(draws,math.ceil(n/length)))
  ix=(starts[:,:,None]+np.arange(length)).reshape(draws,-1)[:,:n]
  dist=gain[ix].mean(1)
  expected=np.stack([gain[j:j+length] for j in range(n-length+1)]).mean(0)[np.arange(n)%length].mean(0)
  null=dist-expected
  ck(np.all(null.std(0)>1e-12),'degenerate')
  p=(1+(null>=mu-.02).sum(0))/(draws+1)
  out[length]=dict(raw=p.tolist(),holm=holm(p).tolist(),gain=mu.tolist(),lower95=(mu-np.quantile(null,.95,axis=0)).tolist(),lag1=[float(np.corrcoef(col[1:],col[:-1])[0,1]) for col in gain.T])
 return out
def report():
 ck(sha(P/'design.json')==load(H/'design_freeze.json')['sha256'],'design changed')
 data=load(H/'aggregate.json')['power_planning']
 plan0=[]
 for item in data:
  se=item['one_test']['se_pp'];z=N.inv_cdf(1-.05/6)
  plan0.append(dict(model=item['model'],case=item['case'],mde_one_sided_pp=(z+N.inv_cdf(.8))*se,power_at_0_5pp=N.cdf(.5/se-z),two_sided_mde_pp=item['six_tests']['mde_pp']))
 r=dict(assumptions='unchanged HAC long run variance, normal approximation. Conservative first Holm threshold.',independent=[power(m=m) for m in [1,6]],old_draws_floor=1/1000,old_family64_first=.05/64,proposed_floor=1/20000,proposed_first=.05/4,planning=plan0,activation=False,real_new_scores=0)
 save(H/'power.json',r);print(r['independent'])
if __name__=='__main__':report()
