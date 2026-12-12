"""Relative value research: explicit dated policy and causal residual signals.
Linear USD-M single-position margin approximation only; not exchange liquidation engine.
"""
import math,re
import numpy as np
from replay import ms,D
from independent_v11 import interval_replay

def maintenance_margin(notional,brackets):
    n=abs(float(notional));prior=0.;last=None
    if not math.isfinite(n) or not brackets:raise ValueError('margin inputs')
    for b in brackets:
        floor,cap,rate,cum=[float(b[k]) for k in ('notionalFloor','notionalCap','maintMarginRatio','cum')]
        if floor!=prior or cap<=floor or not 0<=rate<1 or cum<0 or not all(map(math.isfinite,(floor,cap,rate,cum))):raise ValueError('bracket schema')
        if last is None and cum!=0:raise ValueError('first bracket offset')
        if last is not None and (rate<last[0] or not math.isclose(floor*rate-cum,floor*last[0]-last[1],abs_tol=1e-6,rel_tol=1e-10)):raise ValueError('noncontinuous bracket')
        prior=cap;last=(rate,cum)
    for i,b in enumerate(brackets):
        if float(b['notionalFloor'])<=n<float(b['notionalCap']) or (i==len(brackets)-1 and n==float(b['notionalCap'])):
            return max(0.,n*float(b['maintMarginRatio'])-float(b['cum']))
    raise ValueError('notional beyond verified policy')

def policy_asof(records,symbol,t,known_at=None):
    known_at=t if known_at is None else known_at
    if known_at>t:raise ValueError('future knowledge')
    matches=[]
    for r in records:
        if r['symbol']!=symbol:continue
        if not re.fullmatch('[0-9a-f]{64}',r.get('source_sha256','')):raise ValueError('policy provenance')
        if r.get('account_mode')!='LINEAR_USDM_ISOLATED_SINGLE_POSITION' or r.get('notional_coef_applied') is not True:raise ValueError('unsupported margin policy scope')
        if r['effective_from']<=t<r['effective_to'] and r['available_at']<=known_at:matches.append(r)
    if len(matches)!=1:raise ValueError('historical policy missing or ambiguous')
    maintenance_margin(0,matches[0]['brackets']);return matches[0]

def pair_replay(data,start='2024-01-01',cost=10,lag=0,lookback=120,entry=2.,exit=.5):
    sy=['BTCUSDT','ETHUSDT'];p=np.array([data[s]['perp'] for s in sy],float).transpose(1,0,2);ts=p[:,0,0].astype(np.int64);T=len(ts);j=int(np.flatnonzero(ts==ms(start))[0]);
    if j<lookback or lag not in (0,1) or not 0<=exit<entry or not 0<=cost<=1000 or not np.all(p[:,:,0]==ts[:,None]):raise ValueError('pair spec')
    O=p[:,:,1];C=np.log(p[:,:,4]);fc=np.zeros((T-1,2));W=np.zeros_like(O);z=np.zeros(T);beta=np.ones(T);act=np.zeros(T);signal=0
    for i,s in enumerate(sy):
        for t,r,m in data[s]['f']:
            k=np.searchsorted(ts,t,side='left')-1
            if j<=k<T-1:
                if m is None:raise ValueError('mark missing')
                fc[k,i]+=r*m
    # Initial evaluation position is cash even under lag1 (same as remote pilot).
    for t in range(j,T-1):
        x=C[t-lookback:t,0];y=C[t-lookback:t,1];x=x-x.mean();y=y-y.mean();v=x@x
        b=float(x@y/v) if v>1e-18 else 0.;r=y-b*x;std=np.sqrt(np.mean(r*r));zz=float(r[-1]/std) if std>1e-14 else 0.;prev,prev_beta=signal,beta[t-1]
        if not np.isfinite(zz) or not 0<b<=3 or abs(zz)<exit:signal=0
        elif zz>entry:signal=-1
        elif zz<-entry:signal=1
        a,h=(prev,prev_beta) if lag else (signal,b);z[t]=zz;beta[t]=b;act[t]=a
        if a:W[t]=[-a*h/(1+h),a/(1+h)]
    rows=interval_replay(O,fc,W,j,cost,0,np.zeros((T,2,2)))
    return dict(rows=rows,signal=act[j:T-1],z=z[j:T-1],beta=beta[j:T-1],targets=W[j:T-1],authority=0)

def pca_residual_target(close_log_returns,t,window=120,components=2,lookback=5):
    """Fit PCA on a disjoint preceding training window; project recent returns, neutralize loadings.
    Prototype, not a profitability claim. No full-sample eigensystem or forward labels.
    """
    R=np.asarray(close_log_returns,float)
    if R.ndim!=2:raise ValueError("PCA matrix")
    n=R.shape[1]
    if R.ndim!=2 or not 1<=components<n-1 or t<window+lookback or t>len(R) or not np.isfinite(R[:t]).all():raise ValueError('PCA scope')
    train=R[t-window-lookback:t-lookback];mu=train.mean(0);sd=train.std(0,ddof=1)
    if np.any(sd<1e-9):return np.zeros(n)
    z=(train-mu)/sd;_,_,V=np.linalg.svd(z,full_matrices=False);F=V[:components].T;recent=(R[t-lookback:t]-mu)/sd;res=recent-recent@F@F.T;score=-res.sum(0)/sd
    # Dollar-neutral and neutral to fitted standardized factor returns in dollar exposures.
    A=np.vstack([np.ones(n),(sd[:,None]*F).T]);w=score-A.T@np.linalg.pinv(A@A.T)@(A@score);gross=np.abs(w).sum()
    return w/max(1.,gross)

def calendar_basis(near,far,near_expiry,far_expiry,decision_at):
    if not decision_at<near_expiry<far_expiry or min(near,far)<=0 or not math.isfinite(near+far):raise ValueError('dated futures invalid')
    return math.log(far/near)*365*D/(far_expiry-near_expiry)
