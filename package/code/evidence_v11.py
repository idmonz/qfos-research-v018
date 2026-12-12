"""Fixed-family, synchronized block max-t / stepdown diagnostics; research only."""
import numpy as np
from economic_diagnostics import hac_factor

def stepdown(diff,block=14,reps=3000,seed=1101):
    x=np.asarray(diff,float)
    if x.ndim!=2 or x.shape[1]<1 or len(x)<2*block or reps<100 or not np.isfinite(x).all():raise ValueError('aligned finite panel required')
    n,k=x.shape;mu=x.mean(0);rng=np.random.default_rng(seed);draw=np.empty((reps,k));z=x-mu
    for i in range(reps):
        ix=((rng.integers(n,size=(int(np.ceil(n/block)),1))+np.arange(block))%n).ravel()[:n];draw[i]=z[ix].mean(0)
    se=draw.std(0,ddof=1);valid=se>1e-14;p=[None]*k;adj=[None]*k;ci=[None]*k
    if valid.any():
        ids=np.flatnonzero(valid);b=np.abs(draw[:,ids]/se[ids]);t=np.abs(mu[ids]/se[ids]);order=np.argsort(-t,kind='stable');critical=float(np.quantile(b.max(1),.95,method='higher'));prev=0.
        for j,i in enumerate(order):
            h=int(ids[i]);p[h]=float((1+np.count_nonzero(b[:,i]>=t[i]))/(reps+1));raw=float((1+np.count_nonzero(b[:,order[j:]].max(1)>=t[i]))/(reps+1));prev=max(prev,raw);adj[h]=prev;ci[h]=[float((mu[h]-critical*se[h])*36500),float((mu[h]+critical*se[h])*36500)]
    else:critical=None
    return dict(status='EXPLORATORY_FIXED_FAMILY_NOT_GLOBAL',n=n,k=k,block=block,reps=reps,seed=seed,annual_mean_pct=(mu*36500).tolist(),p_nominal=p,p_stepdown=adj,simultaneous95_pct=ci,critical=critical,global_DSR=None,global_PBO=None,global_SPA=None,authority=0)

def factor_diagnostic(y,X,window=180):
    y=np.asarray(y,float);X=np.asarray(X,float)
    if X.ndim!=2 or len(y)!=len(X) or len(y)<=window or not np.isfinite(X).all() or not np.isfinite(y).all():raise ValueError('factor alignment')
    static=hac_factor(y,X);rolling=[]
    for t in range(window,len(y)):
        a=np.column_stack([np.ones(window),X[t-window:t]])
        if np.linalg.matrix_rank(a)!=a.shape[1]:raise ValueError('rolling factor rank')
        b=np.linalg.lstsq(a,y[t-window:t],rcond=None)[0];rolling.append(dict(t=t,fit_end=t-1,alpha=float(b[0]),beta=b[1:].tolist(),residual=float(y[t]-X[t]@b[1:]),prediction_error=float(y[t]-b[0]-X[t]@b[1:])))
    return dict(static=static,rolling=rolling,annual_residual_pct=float(np.mean([r['residual'] for r in rolling])*36500),description='contemporaneous realized factor attribution; not causal or prospective alpha',authority=0)

def state_factor(factors,window=30):
    """BTC x prior BTC state, same R1 specification; current return excluded from state."""
    f=np.asarray(factors,float)
    if f.ndim!=2 or f.shape[1]!=5 or len(f)<=window or not np.isfinite(f).all() or np.any(f[:,0]<=-1):raise ValueError('state factor inputs')
    s=np.array([1 if np.log1p(f[t-window:t,0]).sum()>=0 else -1 for t in range(window,len(f))]);return np.column_stack([f[window:],f[window:,0]*s])
