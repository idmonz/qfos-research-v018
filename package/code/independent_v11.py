"""Independent interval-accounting audit. No imports from v0.10 replay implementation."""
import numpy as np
DAY=86400000

def interval_replay(O,fc,W,st,bp=10,lag=0,cov=None):
    O=np.asarray(O,float);fc=np.asarray(fc,float);W=np.asarray(W,float)
    if O.shape!=W.shape or fc.shape!=(len(O)-1,O.shape[1]) or st<=lag or not np.isfinite(O).all() or not np.isfinite(fc[st:]).all() or not np.isfinite(W).all() or np.any(O<=0):raise ValueError('replay schema')
    nav=10000.;q=np.zeros(O.shape[1]);rows=[];fee=bp/20000
    if not 0<=fee<.1:raise ValueError('fee')
    for t in range(st,len(O)-1):
        w=W[t-lag];px=O[t];g=np.abs(w).sum()
        if g>1+1e-10:raise ValueError('gross cap')
        def c(n):return fee*np.abs(w*n-q*px).sum()
        post=nav
        for _ in range(20):post=nav-c(post)
        if post<=0 or abs(post+c(post)-nav)>1e-8:raise ValueError('fee solve')
        new=w*post/px;entry=c(post);pnl=new@(O[t+1]-px);fund=-new@fc[t];terminal=np.abs(new*O[t+1]).sum() if t==len(O)-2 else 0;exit_fee=fee*terminal
        nxt=post+pnl+fund-exit_fee
        if nxt<=0:raise ValueError('NAV')
        forecast=0. if cov is None else np.sqrt(max(0,w@cov[t-lag]@w*365))
        rows.append([nxt,nxt/nav-1,pnl,fund,entry,exit_fee,g,forecast,(np.abs((new-q)*px).sum()+terminal)/nav,*new]);q=new;nav=nxt
    return np.array(rows)

def t30(data,start_ms,ddof=1,bp=10,lag=0):
    assets=list(data);K=np.array([data[s]['perp'] for s in assets],float).transpose(1,0,2);ts=K[:,0,0].astype('int64');O=K[:,:,1];C=K[:,:,4];st=int(np.flatnonzero(ts==start_ms)[0]);L=np.vstack([np.zeros(len(assets)),np.diff(np.log(C),axis=0)]);W=np.zeros_like(C);cov=np.zeros((len(C),len(assets),len(assets)));fc=np.zeros((len(C)-1,len(assets)))
    for i,s in enumerate(assets):
        for t,r,m in data[s]['f']:
            j=int(np.searchsorted(ts,t,side='left')-1)
            if 0<=j<len(fc):
                if m is None:
                    if j>=st:raise ValueError('missing settlement mark')
                else:fc[j,i]+=r*m
    for t in range(61,len(C)):
        cov[t]=np.atleast_2d(np.cov(L[t-60:t],rowvar=False,ddof=ddof));w=(C[t-1]>C[t-31]).astype(float)/len(assets);vol=np.sqrt(max(0,w@cov[t]@w*365));W[t]=w*min(1,.06/max(vol,1e-30))
    if st<61+lag:raise ValueError('warmup')
    return interval_replay(O,fc,W,st,bp,lag,cov)
