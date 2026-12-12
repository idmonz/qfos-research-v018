"""Verified raw C6 runner. Resumable per-cell batches; durable full ledgers and diagnostics.
Run only offline; no trading interfaces.
"""
import argparse,pathlib,gzip,json
import numpy as np
from collect import canon,sha,put,load
from dataset_v10 import verify_dataset,perp_input
from replay_v10 import replay_v10,PAIRS,json_ready
from carry_margin_v10 import replay_margin
from evidence_v10 import simultaneous_ci,global_gate

def main():
    p=argparse.ArgumentParser();p.add_argument('dataset');p.add_argument('output');p.add_argument('--start',default='2024-01-01');p.add_argument('--loo',action='store_true');p.add_argument('--no-hmm',action='store_true');a=p.parse_args();d,m=verify_dataset(a.dataset);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True);root=pathlib.Path(__file__).resolve().parents[1];code={p.name:sha(p.read_bytes()) for p in sorted((root/'code').glob('*.py'))};spec=sha((root/'specs/C6_v10_spec.json').read_bytes());base=dict(dataset_id=m['dataset_id'],code=code,spec=spec,start=a.start,end=m['end'],market=m['market'],hmm=not a.no_hmm,loo=a.loo);mp=out/'manifest.json';man=load(mp) if mp.exists() else dict(config=base,status='INCOMPLETE',authority=0,runs={})
    if man['config']!=base:raise ValueError('new run config requires new output')
    jobs=[];sy=list(d)
    if m['market']=='perp':
        groups={'ALL':sy};
        if a.loo:groups.update({'LOO_'+s:[x for x in sy if x!=s] for s in sy})
        for group,symbols in groups.items():
            for cost,lag in ([(10,0)] if group!='ALL' else [(0,0),(10,0),(20,0),(40,0),(10,1)]):jobs.append(dict(group=group,symbols=symbols,cost=cost,lag=lag))
    else:
        for symbols in [sy]+[[s] for s in sy] if len(sy)>1 else [sy]:
            for cost in (10,40):
                for target in (.6,.8):
                    for policy in ('MONTHLY','WEEKLY','DAILY','GUARD'):jobs.append(dict(symbols=symbols,cost=cost,target=target,policy=policy))
    summary=[]
    try:
        man['status']='INCOMPLETE';put(mp,canon(man))
        for job in jobs:
            rid=sha(canon(base|job));f=out/(rid+'.json.gz')
            if rid in man['runs']:
                b=f.read_bytes();assert sha(b)==man['runs'][rid]['sha256'];r=json.loads(gzip.decompress(b))
            else:
                x={s:d[s] for s in job['symbols']}
                if m['market']=='perp':
                    v,buy=perp_input(x);r=replay_v10(v,buy,a.start,m['end'],job['cost'],job['lag'],not a.no_hmm);r['simultaneous_ci']=simultaneous_ci(np.array([[u['ret']-v['ret'] for u,v in zip(r['ledger'][i],r['ledger'][j])] for i,j in PAIRS]).T);r['global_validation']=global_gate(list(r['ledger']),np.array([[x['ret'] for x in z] for z in r['ledger'].values()]).T)
                else:r=replay_margin(x,a.start,m['end'],job['cost'],job['target'],job['policy'])
                b=gzip.compress(canon(json_ready(r)),mtime=0);put(f,b);man['runs'][rid]=dict(job=job,sha256=sha(b),file=f.name);put(mp,canon(man))
            if m['market']=='perp':summary.extend(dict(job=job,model=k,**v) for k,v in r['metrics'].items())
            else:summary.append(dict(job=job,status=r['status'],**r['metrics']))
        put(out/'summary.json',canon(json_ready(summary)));man.update(status='HISTORICAL_REPLAY_NOT_PROMOTED',summary_sha256=sha((out/'summary.json').read_bytes()));man.pop('error',None);put(mp,canon(man))
    except Exception as e:man['error']=repr(e);put(mp,canon(man));raise
if __name__=='__main__':main()
