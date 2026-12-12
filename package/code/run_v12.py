"""Local C7 LOAO and limited governance runner. Separate from exact v10 source runner."""
import argparse,gzip,pathlib,json
import numpy as np
from collect import canon,sha,put,load
from lake_v12 import verify_lake
from dataset_v11 import verify
from c7_replay_v11 import signals,run_case,metrics
from governance_v12 import dsr,cscv,spa

def run(lake,output):
    verify_lake(lake);d,m=verify(pathlib.Path(lake)/'perp');out=pathlib.Path(output);out.mkdir(parents=True,exist_ok=True);mp=out/'manifest.json';cfg=dict(dataset=m['dataset_id'],source='C7_frozen_10bp_lag0',code={p.name:sha(p.read_bytes()) for p in sorted(pathlib.Path(__file__).parent.glob('*.py'))});man=load(mp) if mp.exists() else dict(config=cfg,runs={},authority=0)
    if man['config']!=cfg:raise ValueError('identity changed')
    man['status']='INCOMPLETE';put(mp,canon(man));summary=[]
    for excluded in [None,*d]:
        key=excluded or 'ALL';p=out/(key+'.json.gz')
        if key in man['runs']:
            b=p.read_bytes()
            if sha(b)!=man['runs'][key]:raise ValueError('ledger tamper')
            r={k:np.array(v) for k,v in json.loads(gzip.decompress(b)).items()}
        else:
            r,_,_=run_case(signals({s:v for s,v in d.items() if s!=excluded},m['config']['evaluation_start']),10,0);b=gzip.compress(canon({k:v.tolist() for k,v in r.items()}),mtime=0);put(p,b);man['runs'][key]=sha(b);put(mp,canon(man))
        summary.extend(dict(excluded=excluded,model=k,**metrics(v)) for k,v in r.items())
        if excluded is None:
            names=[k for k in r if '_risk_' not in k and '_gross_' not in k];x=np.stack([r[k][:,1] for k in names],axis=1);g=dict(names=names,dsr=dsr(x),pbo=[cscv(x,b) for b in (8,10,12)],spa=[spa(x,names.index(k)) for k in ('T30','FAM_EW')],global_complete=False,authority=0);put(out/'governance.json',canon(g))
    put(out/'summary.json',canon(summary));man['status']='HISTORICAL_NOT_PROMOTED';man['output_hashes']={k:sha((out/k).read_bytes()) for k in ('summary.json','governance.json')};put(mp,canon(man))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lake');p.add_argument('output');a=p.parse_args();run(a.lake,a.output)
