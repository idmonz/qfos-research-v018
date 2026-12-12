"""C9 research-only common-capital portfolio replay and causal allocation.
All quantities virtual. No exchange execution or margin certification.
"""
import numpy as np
from c7_replay_v11 import FAM
from independent_v11 import interval_replay


def match_targets(a,b,cov,mode):
    a,b,cov=map(lambda x:np.asarray(x,float),(a,b,cov))
    if a.ndim!=2 or a.shape!=b.shape or cov.shape!=(len(a),a.shape[1],a.shape[1]) or not all(np.isfinite(x).all() for x in (a,b,cov)):raise ValueError('match schema')
    def exposure(w):
        if mode=='gross':return np.abs(w).sum(1)
        if mode=='risk':return np.sqrt(np.maximum(0,np.einsum('ti,tij,tj->t',w,cov,w)*365))
        raise ValueError('match mode')
    x,y=exposure(a),exposure(b);m=np.minimum(x,y)
    return tuple(w*np.divide(m,z,out=np.zeros_like(m),where=z>1e-14)[:,None] for w,z in ((a,x),(b,y)))


def family_sleeves(ctx,budgets=None):
    W,O,fc,cov,st,mon,vol,cap=ctx
    stack=np.stack([W[k] for k in FAM],axis=1)
    T,K,N=stack.shape
    b=np.full((T,K),1/K) if budgets is None else np.asarray(budgets,float)
    if b.shape!=(T,K) or not np.isfinite(b).all() or np.any(b<0) or np.any(b.sum(1)>1+1e-12):raise ValueError('budgets')
    s=stack*b[:,:,None];w=s.sum(1);c=np.array([cap(x,t) for t,x in enumerate(w)]);g=np.abs(w).sum(1);ratio=np.divide(np.abs(c).sum(1),g,out=np.ones_like(g),where=g>0)
    return s*ratio[:,None,None]


def replay_sleeves(O,fc,S,st,bp=10,lag=0,mode='net'):
    """Common NAV and identical target weights, net or separate sleeve turnover.
    Separate sleeve trading is a fee counterfactual, not separate collateral accounts.
    Exact self-financing fee fixed point; terminal liquidation included.
    """
    O,fc,S=map(lambda x:np.asarray(x,float),(O,fc,S))
    if O.ndim!=2 or S.ndim!=3 or S.shape[0]!=len(O) or S.shape[2]!=O.shape[1] or fc.shape!=(len(O)-1,O.shape[1]) or S.shape[1]<1 or not 0<=lag<st<len(O)-1 or not 0<=bp<=1000 or mode not in ('net','seg'):raise ValueError('replay spec')
    if not all(np.isfinite(x).all() for x in (O,fc,S)) or np.any(O<=0) or np.any(np.abs(S).sum((1,2))>1+1e-10):raise ValueError('nonfinite or virtual gross cap')
    q=np.zeros(S.shape[1:]);nav=10000.;fee=bp/20000;rows=[]
    for t in range(st,len(O)-1):
        w=S[t-lag];p,p2=O[t:t+2];old=q.copy()
        def turnover(qty,price):
            return float(np.abs(qty.sum(0)*price).sum() if mode=='net' else np.abs(qty*price).sum())
        def traded(N):return turnover(w*N/p-old,p)
        post=nav
        for _ in range(30):post=nav-fee*traded(post)
        q=w*post/p;tr=traded(post);entry=fee*tr
        if post<=0 or abs(post+entry-nav)>1e-8:raise ValueError('fee fixed point')
        v=q.sum(0);pnl=float(v@(p2-p));fund=float(-v@fc[t]);terminal=turnover(q,p2) if t==len(O)-2 else 0.;exit=fee*terminal
        nxt=post+pnl+fund-exit
        if nxt<=0 or abs(nxt-nav-pnl-fund+entry+exit)>1e-7:raise ValueError('NAV reconciliation')
        rows.append([nxt,nxt/nav-1,pnl,fund,entry,exit,(tr+terminal)/nav,np.abs(w.sum(0)).sum(),np.abs(w).sum(),*v]);nav=nxt
    return np.asarray(rows)


def boundary_funding(data,ts,st,snap_ms=1000):
    """Sensitivity only: map events <=snap_ms from a UTC day boundary to that boundary.
    The source timestamp is unchanged and this is NOT a claim about actual settlement order.
    """
    ts=np.asarray(ts,dtype=np.int64);D=86400000
    if len(ts)<2 or not np.all(np.diff(ts)==D) or not 0<=snap_ms< D//2:raise ValueError('timestamp grid')
    fc=np.zeros((len(ts)-1,len(data)));moved=0
    for i,(s,a) in enumerate(data.items()):
        for t,r,m in a['f']:
            near=((int(t)+D//2)//D)*D;u=near if snap_ms and abs(t-near)<=snap_ms else t
            old=int(np.searchsorted(ts,t,side='left')-1);j=int(np.searchsorted(ts,u,side='left')-1)
            if old!=j and j>=st-1:moved+=1
            if 0<=j<len(fc):
                if m is None:
                    if j>=st:raise ValueError('missing mark')
                else:fc[j,i]+=r*m
    return fc,moved


def causal_budgets(ctx,bp=10,window=180,min_mass=20,pseudo=60):
    """New exploratory simple state allocation. Shadow interval t is known at open t+1.
    Strictly uses intervals ending BEFORE decision open, not the same open.
    No HMM claims. Costs already included in shadow PnL; final replay costs once at instrument level.
    """
    W,O,fc,cov,st,mon,vol,cap=ctx;T=len(O);K=len(FAM)
    if window<30 or min_mass<1 or pseudo<=0:raise ValueError('allocation spec')
    sh=np.stack([interval_replay(O,fc,W[k],st,bp,0,cov)[:,1] for k in FAM],axis=1)
    p=np.full(T,.5);r=np.log(O[1:]/O[:-1]).mean(1)
    for t in range(31,T):p[t]=float(r[t-31:t-1].sum()>0)
    b=np.full((T,K),1/K)
    for t in range(st+window+1,T):
        end=t-st-1;h=sh[end-window:end];q=np.column_stack([1-p[t-window-1:t-1],p[t-window-1:t-1]])
        mass=q.sum(0);ess=mass**2/np.maximum((q*q).sum(0),1e-15)
        if min(mass)<min_mass or min(ess)<min_mass:continue
        mu=h.mean(0);sd=np.maximum(h.std(0,ddof=1),1e-5);state=q.T@h/mass[:,None]
        v=np.clip(1+((np.array([1-p[t],p[t]])*mass/(mass+pseudo))@(state-mu))/sd,.5,1.5);b[t]=v/v.sum()
    return b
