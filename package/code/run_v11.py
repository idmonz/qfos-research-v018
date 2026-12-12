"""Durable offline R1 runner: v10 exact source replay plus separate T30 convention audit."""
import argparse,gzip,json,pathlib
import numpy as np
from collect import canon,sha,put,load
from dataset_v11 import verify
from dataset_v10 import perp_input
from replay import ms
from replay_v10 import replay_v10,PAIRS,json_ready
from evidence_v11 import stepdown,factor_diagnostic
from independent_v11 import t30

def run(dataset,output,loo=False,hmm=True):
    d,m=verify(dataset);out=pathlib.Path(output);out.mkdir(parents=True,exist_ok=True);start=m['config']['evaluation_start'];end=m['config']['end'];cfg=dict(dataset_id=m['dataset_id'],start=start,end=end,loo=loo,hmm=hmm,code={p.name:sha(p.read_bytes()) for p in sorted(pathlib.Path(__file__).parent.glob('*.py'))});mp=out/'manifest.json';man=load(mp) if mp.exists() else dict(config=cfg,runs={},authority=0,status='INCOMPLETE')
    if man['config']!=cfg:raise ValueError('run config changed')
    diffs=[];labels=[];summary=[];jobs=[('ALL',list(d),c,l) for c,l in [(0,0),(10,0),(20,0),(40,0),(10,1)]]
    if loo:jobs.extend(('LOO_'+s,[x for x in d if x!=s],10,0) for s in d)
    man['status']='INCOMPLETE';put(mp,canon(man))
    try:
        for g,sy,c,l in jobs:
            job=dict(group=g,symbols=sy,cost=c,lag=l);rid=sha(canon(cfg|job));p=out/(rid+'.json.gz')
            if rid in man['runs']:
                b=p.read_bytes()
                if sha(b)!=man['runs'][rid]['sha256']:raise ValueError('ledger tamper')
                r=json.loads(gzip.decompress(b))
            else:
                x,buy=perp_input({s:d[s] for s in sy});r=replay_v10(x,buy,start,end,c,l,hmm);r['dynamic_attribution']={}
                for model in ('T30','LSC','FAM_EW','ERC_SAFE','RESID_BN','C_HMM'):
                    try:r['dynamic_attribution'][model]=factor_diagnostic([x['ret'] for x in r['ledger'][model][1:]],r['factor_series'])
                    except (ValueError,KeyError) as e:r['dynamic_attribution'][model]={'blocked':str(e)}
                b=gzip.compress(canon(json_ready(r)),mtime=0);put(p,b);man['runs'][rid]=dict(job=job,sha256=sha(b));put(mp,canon(man))
            summary.extend(dict(job=job,model=n,**v) for n,v in r['metrics'].items())
            if g=='ALL':
                for a,b in PAIRS:
                    diffs.append([u['ret']-v['ret'] for u,v in zip(r['ledger'][a],r['ledger'][b])]);labels.append([c,l,a,b])
        audit={str(ddof):t30(d,ms(start),ddof).tolist() for ddof in (0,1)};put(out/'independent_T30.json.gz',gzip.compress(canon(audit),mtime=0));put(out/'summary.json',canon(json_ready(summary)));put(out/'multiple_tests.json',canon(dict(labels=labels,results=stepdown(np.array(diffs).T))));man.update(status='HISTORICAL_REPLAY_NOT_PROMOTED',output_hashes={n:sha((out/n).read_bytes()) for n in ('summary.json','multiple_tests.json','independent_T30.json.gz')});man.pop('error',None);put(mp,canon(man))
    except Exception as e:man['error']=repr(e);put(mp,canon(man));raise
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('dataset');p.add_argument('output');p.add_argument('--loo',action='store_true');p.add_argument('--no-hmm',action='store_true');a=p.parse_args();run(a.dataset,a.output,a.loo,not a.no_hmm)
