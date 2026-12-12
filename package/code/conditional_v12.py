"""Historical sleeve diagnostics. Not instrument netting, no trade authority."""
import numpy as np
from governance_v12 import panel

def sleeve_allocation(returns,prob,lag=0,extra_fee_bp=5,window=180,min_mass=20,pseudo=60):
    x=panel(returns);p=np.asarray(prob,float);n,k=x.shape
    if p.shape!=(n,) or not np.isfinite(p).all() or np.any((p<0)|(p>1)) or lag not in (0,1) or extra_fee_bp<0:raise ValueError('allocation spec')
    W=np.full((n,k),1/k)
    for t in range(n):
        j=t-lag
        if j<window:continue
        h=x[j-window:j];q=np.stack([1-p[j-window:j],p[j-window:j]],axis=1);mass=q.sum(0);ess=mass**2/np.maximum(1e-15,(q*q).sum(0))
        if min(mass)<min_mass or min(ess)<min_mass:continue
        mu=h.mean(0);sd=np.maximum(h.std(0,ddof=1),1e-5);state=q.T@h/mass[:,None];v=np.clip(1+((np.array([1-p[j],p[j]])*mass/(mass+pseudo))@(state-mu))/sd,.5,1.5);W[t]=v/v.sum()
    turn=np.abs(np.diff(np.vstack([np.full((1,k),1/k),W]),axis=0)).sum(1);r=(W*x).sum(1)-turn*extra_fee_bp/10000
    return dict(returns=r,weights=W,turnover=turn,authority=0,status='SLEEVE_DIAGNOSTIC_NOT_EXECUTABLE_NETTING')

def simple_probability(t30,window=30):
    r=np.asarray(t30,float);p=np.full(len(r),.5)
    if not np.isfinite(r).all():raise ValueError('return')
    for t in range(window,len(r)):p[t]=float(r[t-window:t].sum()>0)
    return p
