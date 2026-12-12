"""Multiple comparison diagnostics for synchronized local return panels.
Global DSR/PBO/SPA fail closed without a complete experiment lineage and common observations.
This max-t simultaneous CI is not Hansen SPA and must not be labeled SPA.
"""
import numpy as np

def simultaneous_ci(diff,block=14,reps=2000,seed=61010):
    x=np.asarray(diff,float)
    if x.ndim!=2 or len(x)<2*block or not np.isfinite(x).all():raise ValueError('aligned differences')
    n,k=x.shape;rng=np.random.default_rng(seed);mu=x.mean(0);starts=rng.integers(0,n,size=(reps,int(np.ceil(n/block))));ix=(starts[:,:,None]+np.arange(block))%n;draw=x[ix.reshape(reps,-1)[:,:n]].mean(1);se=draw.std(0,ddof=1);valid=se>1e-14
    if not valid.any():return dict(status='DEGENERATE',ci=None)
    q=np.quantile(np.max(abs((draw[:,valid]-mu[valid])/se[valid]),axis=1),.95);ci=np.stack([mu-q*se,mu+q*se],axis=1)
    return dict(status='EXPLORATORY_FAMILYWISE_CI',method='paired circular block simultaneous max standardized deviation',mean_daily=mu.tolist(),ci95_daily=ci.tolist(),critical=float(q),block=block,reps=reps,complete_global_trial_history=False)

def global_gate(trials,return_panel,global_inventory_complete=False):
    if not global_inventory_complete or len(trials)!=len(set(trials)) or np.asarray(return_panel).ndim!=2 or np.asarray(return_panel).shape[1]!=len(trials):return dict(status='BLOCKED_INCOMPLETE_GLOBAL_TRIAL_PANEL',DSR=None,PBO=None,SPA=None,authority=0)
    return dict(status='REQUIRES_PRESPECIFIED_TESTS_AND_INDEPENDENT_REVIEW',DSR=None,PBO=None,SPA=None,authority=0)
