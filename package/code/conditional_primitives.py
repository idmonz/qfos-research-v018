"""v0.10 gated prototypes: forward filter, calendar-indexed conditional mean.
No HMM fit or economic evidence, never use full-sample smoothed labels as trade features."""
import numpy as np
from scipy.special import logsumexp

def forward_filter(log_emission,transition,prior):
    L=np.asarray(log_emission,float);A=np.asarray(transition,float);p=np.asarray(prior,float)
    if L.ndim!=2 or A.shape!=(L.shape[1],L.shape[1]) or p.shape!=(L.shape[1],) or np.any(A<=0) or np.any(p<=0) or not np.allclose(A.sum(1),1) or not np.isclose(p.sum(),1) or not np.isfinite(L).all():raise ValueError('invalid fixed HMM inputs')
    a=np.log(p);out=[]
    for i,l in enumerate(L):
        if i:a=logsumexp(a[:,None]+np.log(A),axis=0)
        a=a+l;a-=logsumexp(a);out.append(np.exp(a))
    return np.array(out)

def conditional_mean_calendar(r,mask,pseudo=60,lags=7,min_obs=30):
    """Shrink state mean toward unconditional mean; HAC influence on actual calendar.
    Diagnostic SE, not calibrated posterior or trading threshold."""
    r=np.asarray(r,float);mask=np.asarray(mask,bool);n=len(r);m=int(mask.sum())
    if r.shape!=mask.shape or n<90 or m<min_obs or not np.isfinite(r).all():return None
    un=r.mean();st=r[mask].mean();a=m/(m+pseudo);mu=a*st+(1-a)*un
    influence=a*mask*(r-st)*n/m+(1-a)*(r-un);v=np.mean(influence**2)
    for l in range(1,min(lags,n-1)+1):v+=2*(1-l/(lags+1))*np.dot(influence[l:],influence[:-l])/n
    return {'mean':float(mu),'se':float(np.sqrt(max(v,0)/n)),'n_calendar':n,'n_state':m,'method':'fixed-shrinkage calendar HAC diagnostic'}
