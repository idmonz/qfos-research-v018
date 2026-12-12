"""C6 causal research allocation and signal primitives; no orders.
Weights clipped after ERC are NOT equal-risk contributions. Unallocated budgets stay cash.
"""
import numpy as np
from economic_diagnostics import erc
from conditional_primitives import forward_filter
from scipy.special import logsumexp

FAM=('F_TREND','F_X','F_FUND','F_REV','F_SHOCK')
def beta_project(w,R):
    w=np.asarray(w,float);R=np.asarray(R,float)
    if R.ndim!=2 or len(R)<30 or R.shape[1]!=len(w) or not np.isfinite(R).all() or not np.isfinite(w).all():raise ValueError('beta input')
    m=R.mean(1);v=np.mean((m-m.mean())**2)
    if v<1e-12:return np.zeros_like(w),None
    beta=((R-R.mean(0))*(m-m.mean())[:,None]).mean(0)/v
    A=np.stack([np.ones(len(w)),beta]);p=w-A.T@np.linalg.pinv(A@A.T,rcond=1e-12)@(A@w)
    g=np.abs(p).sum();p*=min(1,np.abs(w).sum()/g) if g>1e-12 else 0
    if np.max(abs(A@p))>1e-9:raise ValueError('neutrality')
    return p,beta

def rank_buffer(score,old=None,k=2,extra=1):
    score=np.asarray(score,float);n=len(score)
    if n<2*(k+extra) or not np.isfinite(score).all():raise ValueError('buffer universe')
    order=np.lexsort((np.arange(n),score));low=list(order);high=low[::-1];old=np.zeros(n) if old is None else np.asarray(old)
    # retain only incumbent positions still within rank band; deterministic tie order
    L=[j for j in high[:k+extra] if old[j]>0][:k];S=[j for j in low[:k+extra] if old[j]<0][:k]
    for j in high:
        if len(L)==k:break
        if j not in L and j not in S:L.append(j)
    for j in low:
        if len(S)==k:break
        if j not in S and j not in L:S.append(j)
    w=np.zeros(n);w[L]=.5/k;w[S]=-.5/k;return w

def budgets(H,activity,min_active=12,cap=.25):
    H=np.asarray(H,float);activity=np.asarray(activity,bool)
    if H.shape!=activity.shape or H.ndim!=2 or not np.isfinite(H).all():raise ValueError('history')
    n=H.shape[1];cnt=activity.sum(0);sd=H.std(0);base=sd>1e-7
    def solve(idx,floor=False):
        out=np.zeros(n);idx=np.flatnonzero(idx)
        if not len(idx):return out
        x=H[:,idx];sig=x.std(0);S=np.atleast_2d(np.cov(x,rowvar=False,ddof=0));C=.5*S+.5*np.diag(np.diag(S))
        if floor:
            f=np.array([np.sqrt(np.mean(H[activity[:,j],j]**2))*.5 for j in idx]);s=np.maximum(sig,f);C=C/np.outer(sig,sig)*np.outer(s,s)
        out[idx]=1 if len(idx)==1 else erc(C)[0];return out
    raw=solve(base);active=solve(base&(cnt>=min_active));safe=solve(base&(cnt>=min_active),True)
    return {'raw':raw,'cap':np.minimum(raw,cap),'active':active,'safe':np.minimum(safe,cap),'counts':cnt}

def market_budget(H,labels,prob,min_total=90,min_state=20,pseudo=60):
    """Bounded conditional mean tilt, not a fitted return forecast or posterior LCB."""
    H=np.asarray(H,float);labels=np.asarray(labels,int);p=np.asarray(prob,float);n=H.shape[1]
    if len(H)<min_total or min(np.sum(labels==0),np.sum(labels==1))<min_state:return np.ones(n)/n
    mu=H.mean(0);sd=np.maximum(H.std(0),1e-5);delta=np.zeros(n)
    for s in (0,1):
        x=H[labels==s];delta+=p[s]*len(x)/(len(x)+pseudo)*(x.mean(0)-mu)
    v=np.clip(1+delta/sd,.5,1.5);return v/v.sum()

def fit_hmm(X,iterations=20):
    """Two-state diagonal Gaussian HMM fit strictly on training window. EM smoothing training only."""
    X=np.asarray(X,float)
    if X.ndim!=2 or len(X)<120 or not np.isfinite(X).all():raise ValueError('HMM train')
    mean=X.mean(0);scale=np.maximum(X.std(0),1e-8);z=(X-mean)/scale
    # initialize on first feature (market trend); deterministic ordered labels after fit
    mask=z[:,0]>=np.median(z[:,0]);M=np.stack([z[~mask].mean(0),z[mask].mean(0)]) if mask.any() and (~mask).any() else np.stack([-np.ones(z.shape[1]),np.ones(z.shape[1])]);V=np.ones_like(M);A=np.array([[.9,.1],[.1,.9]]);p=np.ones(2)/2
    def emit(z,M,V):return -.5*np.sum(np.log(2*np.pi*V)[None,:,:]+(z[:,None,:]-M[None,:,:])**2/V[None,:,:],axis=2)
    for _ in range(iterations):
        L=emit(z,M,V);N=len(z);a=np.empty((N,2));b=np.zeros((N,2));a[0]=np.log(p)+L[0]
        for t in range(1,N):a[t]=L[t]+logsumexp(a[t-1,:,None]+np.log(A),axis=0)
        for t in range(N-2,-1,-1):b[t]=logsumexp(np.log(A)+L[t+1][None,:]+b[t+1][None,:],axis=1)
        g=np.exp(a+b-logsumexp(a+b,axis=1)[:,None]);logxi=a[:-1,:,None]+np.log(A)[None,:,:]+L[1:,None,:]+b[1:,None,:];xi=np.exp(logxi-logsumexp(logxi,axis=(1,2))[:,None,None]);A=xi.sum(0)+1.;A/=A.sum(1)[:,None];p=(g[0]+.1)/1.2
        mass=g.sum(0);M=g.T@z/mass[:,None];V=np.maximum(.05,np.stack([np.sum(g[:,s,None]*(z-M[s])**2,axis=0)/mass[s] for s in (0,1)]))
    order=np.argsort(M[:,0]);return dict(mean=mean,scale=scale,M=M[order],V=V[order],A=A[np.ix_(order,order)],p=p[order])

def hmm_predict(model,X):
    z=(np.asarray(X,float)-model['mean'])/model['scale'];M,V=model['M'],model['V'];L=-.5*np.sum(np.log(2*np.pi*V)[None,:,:]+(z[:,None,:]-M[None,:,:])**2/V[None,:,:],axis=2)
    return forward_filter(L,model['A'],model['p'])


def soft_state_budget(H,prob_history,prob,pseudo=60,min_ess=20,min_total=60,max_entropy=.95):
    """Historical causal posterior-weighted reward. ESS gate; no posterior -> EW.
    Entropy is normalized by log(2); no cash starvation on ambiguity.
    """
    H=np.asarray(H,float);Q=np.asarray(prob_history,float);p=np.asarray(prob,float);n=H.shape[1];ew=np.ones(n)/n
    if len(H)<min_total:return ew
    if Q.shape!=(len(H),2) or not np.isfinite(Q).all() or not np.allclose(Q.sum(1),1) or np.any(Q<0) or p.shape!=(2,) or not np.isclose(p.sum(),1):raise ValueError('probabilities')
    if -np.sum(p*np.log(np.maximum(p,1e-15)))/np.log(2)>max_entropy:return ew
    mu=H.mean(0);sd=np.maximum(H.std(0),1e-5);delta=np.zeros(n)
    for j in range(2):
        q=Q[:,j];mass=q.sum();ess=mass**2/max(1e-15,q@q)
        if ess<min_ess or mass<min_ess:return ew
        delta+=p[j]*mass/(mass+pseudo)*(q@H/mass-mu)
    v=np.clip(1+delta/sd,.5,1.5);return v/v.sum()
