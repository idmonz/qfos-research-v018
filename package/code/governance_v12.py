"""Limited-family governance; explicit trial-count assumptions; no live authority.
CSCV contiguous partitions, aligned performance, stationary-bootstrap SPA-style test.
Use arch.bootstrap.SPA as independent reference when installed.
"""
import itertools,math
import numpy as np
from scipy.stats import norm,rankdata

def panel(x):
    x=np.asarray(x,float)
    if x.ndim!=2 or x.shape[0]<40 or x.shape[1]<2 or not np.isfinite(x).all() or (x<=-1).any():raise ValueError('aligned finite return matrix')
    if np.any(x.std(0,ddof=1)<1e-14):raise ValueError('constant candidate; define treatment before selection')
    return x

def sharpe(x):return x.mean(0)/np.maximum(x.std(0,ddof=1),1e-15)

def dsr(x,trial_counts=(24,100,684)):
    x=panel(x);n,k=x.shape;s=sharpe(x);i=int(np.argmax(s));r=x[:,i];e=r-r.mean();v=np.mean(e**2);sk=np.mean(e**3)/v**1.5;ku=np.mean(e**4)/v**2;sig=s.std(ddof=1);den=np.sqrt(1-sk*s[i]+(ku-1)/4*s[i]**2);out=[]
    for m in trial_counts:
        if not isinstance(m,int) or m<2:raise ValueError('trial count')
        t=sig*((1-np.euler_gamma)*norm.ppf(1-1/m)+np.euler_gamma*norm.ppf(1-1/(m*np.e)));out.append(dict(assumed_trials=m,threshold_annualized=float(t*np.sqrt(365)),dsr=float(norm.cdf((s[i]-t)*np.sqrt(n-1)/den))))
    return dict(winner=i,annual_sharpe=float(s[i]*np.sqrt(365)),skew=float(sk),kurtosis=float(ku),scenarios=out,status='IID_APPROX_OBSERVED_FAMILY_DISPERSION_NOT_GLOBAL',authority=0)

def cscv(x,blocks=10):
    x=panel(x);n,k=x.shape
    if blocks<4 or blocks>16 or blocks%2 or n//blocks<5:raise ValueError('CSCV blocks')
    cuts=np.arange(blocks+1)*n//blocks;parts=[x[cuts[j]:cuts[j+1]] for j in range(blocks)];scores=[];wins=np.zeros(k,int);neg=0
    for comb in itertools.combinations(range(blocks),blocks//2):
        ids=set(comb);a=np.concatenate([p for i,p in enumerate(parts) if i in ids]);b=np.concatenate([p for i,p in enumerate(parts) if i not in ids]);i=int(np.argmax(sharpe(a)));s=sharpe(b);r=float(rankdata(s,method='average')[i]/(k+1));scores.append(math.log(r/(1-r)));wins[i]+=1;neg+=int(s[i]<0)
    return dict(blocks=blocks,splits=len(scores),pbo=float(np.mean(np.array(scores)<=0)),negative_oos=neg/len(scores),wins=wins.tolist(),logits=scores,status='HISTORICAL_CSCV_NEAR_EQUAL_CONTIGUOUS_BLOCKS',authority=0)

def spa(x,benchmark,block=14,reps=1500,seed=12012026):
    x=panel(x);n,k=x.shape
    if not 0<=benchmark<k or not 2<=block<=n//2 or reps<100:raise ValueError('SPA spec')
    ids=[i for i in range(k) if i!=benchmark];d=x[:,ids]-x[:,[benchmark]];mu=d.mean(0);rng=np.random.default_rng(seed);draw=np.empty((reps,len(ids)))
    for b in range(reps):
        restart=rng.random(n)<1/block;restart[0]=True;j=rng.integers(n,size=n);ix=np.empty(n,int);ix[0]=j[0]
        for t in range(1,n):ix[t]=j[t] if restart[t] else (ix[t-1]+1)%n
        draw[b]=d[ix].mean(0)-mu
    se=draw.std(0,ddof=1);valid=se>1e-14
    if not valid.all():raise ValueError('zero variance differential; preregister duplicate handling')
    z=mu/se;obs=max(0.,float(z.max()));cut=-np.sqrt(2*np.log(np.log(n)));pv={}
    for name,center in [('lower',np.minimum(mu,0)),('consistent',np.where(z<cut,mu,0)),('upper',np.zeros_like(mu))]:
        stat=np.maximum(0,((draw+center)/se).max(1));pv[name]=float((1+np.count_nonzero(stat>=obs))/(reps+1))
    return dict(benchmark=benchmark,best=ids[int(np.argmax(z))],block=block,reps=reps,observed=obs,pvalues=pv,status='HANSEN_STYLE_STATIONARY_BOOTSTRAP_REFERENCE_PARITY_PENDING',authority=0)

def arch_reference(x,benchmark,block=14,reps=1500,seed=12012026):
    from arch.bootstrap import SPA
    x=panel(x);a=SPA(-x[:,benchmark],-np.delete(x,benchmark,axis=1),block_size=block,reps=reps,bootstrap='stationary',studentize=True,seed=seed);a.compute();return a.pvalues.to_dict()
