"""v0.9 research primitives; no evidence of actual alpha until raw full replay."""
import numpy as np
from scipy.optimize import minimize
from scipy import stats

def erc(cov, budgets=None):
    """Long-only sleeve budgets, positive definite covariance, exact RC check.
    Signed instrument weights are not ERC budget weights. No hidden fallback."""
    S=np.asarray(cov,float);n=len(S);b=np.ones(n)/n if budgets is None else np.asarray(budgets,float)
    if S.shape!=(n,n) or not np.allclose(S,S.T) or not np.isfinite(S).all() or np.linalg.eigvalsh(S).min()<=0 or np.any(b<=0) or not np.isclose(b.sum(),1):raise ValueError('ERC requires SPD covariance and positive normalized budgets')
    scale=np.mean(np.diag(S)); A=S/scale
    f=lambda x:.5*x@A@x-b@np.log(x)
    jac=lambda x:A@x-b/x
    r=minimize(f,np.sqrt(b/np.diag(A)),jac=jac,bounds=[(1e-10,None)]*n,method='L-BFGS-B',options={'ftol':1e-15,'gtol':1e-10,'maxiter':10000})
    # A line search can report abnormal termination at a valid ERC solution.
    # Positive weights with the original risk-contribution residual certify the result.
    if not np.isfinite(r.x).all() or np.any(r.x<=0):
        raise ValueError('ERC convergence/RC failure')
    w=r.x/r.x.sum();rc=w*(S@w)/(w@S@w)
    if not np.isfinite(rc).all() or np.max(np.abs(rc-b))>1e-6:raise ValueError('ERC convergence/RC failure')
    return w,rc

def shrink_cov(x,lam=.5):
    """Fixed diagonal shrinkage, NOT Ledoit-Wolf estimator."""
    x=np.asarray(x,float)
    if x.ndim!=2 or len(x)<2 or not np.isfinite(x).all() or not 0<lam<=1:raise ValueError('invalid covariance inputs')
    S=np.cov(x,rowvar=False,ddof=1);S=(1-lam)*S+lam*np.diag(np.diag(S))
    if np.any(np.diag(S)<=1e-14):raise ValueError('inactive sleeve; explicit removal needed')
    return S

def hac_factor(y,X,lags=7):
    """Descriptive contemporaneous factor regression; not causal or ex ante predictor."""
    y=np.asarray(y,float);X=np.asarray(X,float);X=np.column_stack([np.ones(len(y)),X]);n,k=X.shape
    if n<=k+lags or np.linalg.matrix_rank(X)<k or not np.isfinite(X).all() or not np.isfinite(y).all():raise ValueError('factor rank/coverage')
    b=np.linalg.lstsq(X,y,rcond=None)[0];e=y-X@b;g=X*e[:,None];meat=g.T@g
    for l in range(1,lags+1):
        z=g[l:].T@g[:-l];meat+=(1-l/(lags+1))*(z+z.T)
    bread=np.linalg.inv(X.T@X);se=np.sqrt(np.maximum(0,np.diag(bread@meat@bread*n/(n-k))))
    return {'alpha_daily':float(b[0]),'alpha_hac_se':float(se[0]),'beta':b[1:].tolist(),'alpha_t':float(b[0]/se[0]) if se[0]>0 else None,'r2':float(1-e@e/np.sum((y-y.mean())**2)) if np.std(y)>0 else None,'n':n}

def paired_block_ci(a,b,block=14,reps=2000,seed=42):
    """Paired circular moving-block bootstrap on synchronized net return difference."""
    a=np.asarray(a,float);b=np.asarray(b,float)
    if a.shape!=b.shape or a.ndim!=1 or len(a)<2*block or not np.isfinite(a-b).all():raise ValueError('paired coverage')
    x=a-b;n=len(x);rng=np.random.default_rng(seed);starts=rng.integers(0,n,size=(reps,int(np.ceil(n/block))));ix=(starts[:,:,None]+np.arange(block))%n;draw=x[ix.reshape(reps,-1)[:,:n]].mean(axis=1);return {'mean_daily_diff':float(x.mean()),'ci95_daily':np.quantile(draw,[.025,.975]).tolist(),'block':block,'replicates':reps,'seed':seed,'not_multiple_testing_adjusted':True}

def pit_eligible(records,t,min_age_ms):
    """Bitemporal membership filter; requires historical effective and available timestamps.
    No records -> fail; current exchangeInfo cannot establish historic PIT membership."""
    if not records:raise ValueError('PIT source absent')
    out=[]
    for r in records:
        if not all(k in r for k in ('symbol','available_at','effective_from','effective_to','listed_at','status')):raise ValueError('PIT schema')
        if r['available_at']<=t and r['effective_from']<=t<r['effective_to'] and r['listed_at']+min_age_ms<=t and r['status']=='TRADING':out.append(r['symbol'])
    if len(set(out))!=len(out):raise ValueError('ambiguous PIT intervals')
    return sorted(out)
