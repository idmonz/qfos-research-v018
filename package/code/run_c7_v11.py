"""Run the separately frozen C7 definition. Save complete ledger for every cell."""
import argparse,gzip,pathlib,json
import numpy as np
from collect import canon,sha,put,load
from dataset_v11 import verify
from c7_replay_v11 import signals,run_case,metrics,CASES,CMP
from evidence_v11 import stepdown,factor_diagnostic,state_factor

def run(dataset,output):
    d,m=verify(dataset);out=pathlib.Path(output);out.mkdir(parents=True,exist_ok=True);ctx=signals(d,m['config']['evaluation_start']);mp=out/'manifest.json';cfg=dict(dataset_id=m['dataset_id'],spec='C7_fixed_universe_sample_cov_v1',code={p.name:sha(p.read_bytes()) for p in sorted(pathlib.Path(__file__).parent.glob('*.py'))});man=load(mp) if mp.exists() else dict(config=cfg,runs={},status='INCOMPLETE',authority=0)
    if man['config']!=cfg:raise ValueError('run identity changed')
    diff=[];labels=[];summary=[];man['status']='INCOMPLETE';put(mp,canon(man))
    for bp,lag in CASES:
        key=f'{bp}bp_lag{lag}';p=out/(key+'.json.gz')
        if key in man['runs']:
            b=p.read_bytes()
            if sha(b)!=man['runs'][key]:raise ValueError('ledger changed')
            a=json.loads(gzip.decompress(b));rows={k:np.array(v) for k,v in a['ledger'].items()}
        else:
            rows,factors,bud=run_case(ctx,bp,lag);a=dict(ledger={k:v.tolist() for k,v in rows.items()},factors=factors.tolist(),budgets={k:np.asarray(v).tolist() for k,v in bud.items()},factor_diagnostics={},authority=0)
            if len(factors)>210:
                for k in ['T30','EQ1','EQ2','FAM_EW','ERC_SAFE','ERC_ACTIVE','RESID_REV','RESID_BN','ADD_RESID','ADD_BN']:
                    try:a['factor_diagnostics'][k]=factor_diagnostic(rows[k][30:,1],state_factor(factors))
                    except ValueError as e:a['factor_diagnostics'][k]={'blocked':str(e)}
            b=gzip.compress(canon(a),mtime=0);put(p,b);man['runs'][key]=sha(b);put(mp,canon(man))
        summary.extend(dict(config=key,model=k,**metrics(v)) for k,v in rows.items())
        for label,_,_ in CMP:
            for mode in ('risk','gross'):
                prefix=f'{label}_{mode}';diff.append(rows[prefix+'_test'][:,1]-rows[prefix+'_base'][:,1]);labels.append([key,prefix])
    put(out/'summary.json',canon(summary));put(out/'multiple_tests.json',canon(dict(labels=labels,results=stepdown(np.array(diff).T))));man.update(status='HISTORICAL_REPLAY_NOT_PROMOTED',output_hashes={n:sha((out/n).read_bytes()) for n in ('summary.json','multiple_tests.json')});put(mp,canon(man))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('dataset');p.add_argument('output');a=p.parse_args();run(a.dataset,a.output)
