"""C9 local reproducibility, portfolio netting, exposure ablation and PCA research.
Runs only after the full verified C8 lake is available; no network/live authority.
"""
import argparse,pathlib,gzip
import numpy as np
from collect import canon,sha,put
from dataset_v11 import verify
from lake_v12 import verify_lake
from c7_replay_v11 import signals,metrics
from independent_v11 import interval_replay
from portfolio_v13 import match_targets,family_sleeves,replay_sleeves,boundary_funding,causal_budgets
from relative_v12 import pca_residual_target
from evidence_v11 import stepdown
from economic_diagnostics import hac_factor

CASES=((10,0),(40,0),(10,1))
def summary(a,netting=False):
    if netting:
        a=np.column_stack([a[:,:6],a[:,7],np.zeros(len(a)),a[:,6],a[:,9:]])
    r=a[:,1];return metrics(a)|dict(sharpe=float(r.mean()/r.std(ddof=1)*np.sqrt(365)) if r.std(ddof=1)>0 else None,turnover=float(a[:,8].sum()),avg_gross=float(a[:,6].mean()))

def compute(d,start):
    ctx=signals(d,start);W,O,fc,cov,st,mon,vol,cap=ctx;ts=np.array([r[0] for r in next(iter(d.values()))['perp']],dtype=np.int64)
    a,b=match_targets(W['T30'],W['EQ1'],cov,'risk');c,e=match_targets(W['T30'],W['EQ1'],cov,'gross');w={k:W[k] for k in ('T30','EQ1','EQ2','FAM_EW')};w.update(T30_R=a,EQ1_R=b,T30_G=c,EQ1_G=e)
    C=np.array([[r[4] for r in d[s]['perp']] for s in d]).T;R=np.vstack([np.zeros(C.shape[1]),np.diff(np.log(C),axis=0)]);p=np.zeros_like(C)
    for t in range(125,len(C)):
        p[t]=cap(pca_residual_target(R,t),t)
    w['PCA_R1']=p
    fs,moved=boundary_funding(d,ts,st);S=family_sleeves(ctx);results={};rows=[];diff=[];labels=[]
    for bp,lag in CASES:
        key=f'{bp}bp_lag{lag}';led={k:interval_replay(O,fc,x,st,bp,lag,cov) for k,x in w.items()};ns={mode:replay_sleeves(O,fc,S,st,bp,lag,mode) for mode in ('net','seg')}
        if not np.allclose(led['FAM_EW'][:,:6],ns['net'][:,:6],atol=1e-8,rtol=1e-10):raise ValueError('FAM_EW parity')
        ns['conditional_net']=replay_sleeves(O,fc,family_sleeves(ctx,causal_budgets(ctx,bp)),st,bp,lag,'net')
        led['EQ1_SNAP']=interval_replay(O,fs,W['EQ1'],st,bp,lag,cov)
        rows.extend(dict(case=key,model=k,**summary(v)) for k,v in led.items());rows.extend(dict(case=key,model=k,**summary(v,True)) for k,v in ns.items())
        for x,y in [('EQ1_R','T30_R'),('EQ1_G','T30_G'),('EQ1','T30'),('PCA_R1','FAM_EW')]:diff.append(led[x][:,1]-led[y][:,1]);labels.append([key,x,y])
        diff.append(ns['conditional_net'][:,1]-ns['net'][:,1]);labels.append([key,'conditional_net','net'])
        results[key]={'standard':{k:v.tolist() for k,v in led.items()},'netting':{k:v.tolist() for k,v in ns.items()}}
    return dict(summary=rows,ledger=results,moved_boundary=moved,tests=dict(labels=labels,result=stepdown(np.array(diff).T)),authority=0)

def run(lake,out):
    _,m=verify_lake(lake);d,p=verify(pathlib.Path(lake)/'perp');out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True)
    if (out/'manifest.json').exists():raise ValueError('choose fresh output directory')
    cfg=dict(lake_id=m['lake_id'],dataset_id=p['dataset_id'],code={x.name:sha(x.read_bytes()) for x in pathlib.Path(__file__).parent.glob('*.py')},authority=0,status='INCOMPLETE');put(out/'manifest.json',canon(cfg))
    try:
        r=compute(d,p['config']['evaluation_start']);put(out/'summary.json',canon({k:v for k,v in r.items() if k!='ledger'}));put(out/'ledger.json.gz',gzip.compress(canon(r['ledger']),mtime=0));cfg.update(status='HISTORICAL_NOT_PROMOTED',outputs={k:sha((out/k).read_bytes()) for k in ('summary.json','ledger.json.gz')})
    except Exception as exc:
        cfg['error']=repr(exc);put(out/'manifest.json',canon(cfg));raise
    put(out/'manifest.json',canon(cfg))
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('lake');a.add_argument('out');q=a.parse_args();run(q.lake,q.out)
