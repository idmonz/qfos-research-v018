"""Actual C3 full raw-derived JS/Python comparison, for an accessible local dataset.
Not executed on full actual data in this release. Only C3 short complete-marks window.
"""
import argparse, pathlib, tempfile, subprocess, json,gzip,numpy as np
from collect import project,load,canon,sha,put
from replay import replay
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('dataset');p.add_argument('output');p.add_argument('--start',default='2026-08-15');a=p.parse_args();src=pathlib.Path(a.dataset);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
    m=load(src/'manifest.json');data=project(src,m);body=canon(data)
    identity=dict(start=m['start'],end=m['end'],symbols=m['symbols'],pages=m['pages'],projection_sha256=m['projection_sha256'])
    if m['status']!='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED' or sha(body)!=m['projection_sha256'] or body!=(src/'projection.json').read_bytes() or sha(canon(identity))!=m['dataset_id']:raise ValueError('raw dataset identity')
    data={s:data[s] for s in m['symbols']};end=m['end'];js=ROOT/'legacy_v07/code/research_core.mjs';rm={'status':'INCOMPLETE','dataset_id':m['dataset_id'],'python_sha256':sha((ROOT/'code/replay.py').read_bytes()),'js_sha256':sha(js.read_bytes()),'spec_sha256':sha((ROOT/'legacy_v07/specs/C3_research_spec.json').read_bytes()),'start':a.start,'end':end,'authority':0,'cases':[]};mp=out/'parity_manifest.json';put(mp,canon(rm))
    try:
        with tempfile.TemporaryDirectory() as td:
            f=pathlib.Path(td)/'projection.json';f.write_text(json.dumps(data,allow_nan=False))
            for cost,lag in [(10,0),(20,0),(40,0),(10,1)]:
                script=f'import {{replay}} from {json.dumps(js.as_uri())};import fs from "node:fs";console.log(JSON.stringify(replay(JSON.parse(fs.readFileSync({json.dumps(str(f))})),{cost},{lag},{json.dumps(a.start)},{json.dumps(end)},true)))';j=json.loads(subprocess.check_output(['node','--input-type=module','-e',script]));py=replay(data,cost,lag,a.start,end)
                err={};rows=0;count=0
                for model,rr in py['ledger'].items():
                    if len(rr)!=len(j['ledger'][model]):raise ValueError('ledger length')
                    for x,y in zip(rr,j['ledger'][model]):
                        rows+=1
                        for k,v in x.items():
                            x1,y1=np.asarray(v),np.asarray(y[k]);d=np.abs(x1-y1);err[k]=max(err.get(k,0),float(d.max()));count+=d.size
                            if not np.allclose(x1,y1,atol=1e-8,rtol=1e-10) or (k=='t' and np.any(d!=0)):raise ValueError(f'parity mismatch {model} {x["t"]} {k}')
                metrics=max(abs(v-j['metrics'][s][k]) for s,d in py['metrics'].items() for k,v in d.items());budgets=max(float(np.max(np.abs(np.asarray(x['b'])-y['b']))) for x,y in zip(py['diag'],j['diag']));labels=max(abs(x['ret']-y['ret']) for s in py['shadow_labels'] for x,y in zip(py['shadow_labels'][s],j['shadow_labels'][s]));
                if metrics>1e-7 or budgets>1e-9 or labels>1e-9:raise ValueError('metric/budget/label parity')
                files={}
                for id,obj in [('JS',j),('PY',py)]:
                    name=f'{id}_{cost}_{lag}.json.gz';b=gzip.compress(canon(obj),mtime=0);put(out/name,b);files[name]=sha(b)
                rm['cases'].append(dict(cost=cost,lag=lag,rows=rows,scalar_checks=count,max_abs=err,metrics_max=metrics,budgets_max=budgets,labels_max=labels,files=files));put(mp,canon(rm))
        rm['status']='ROW_PARITY_PASS_FOR_PROVIDED_RAW_DATASET_NOT_PROMOTED';put(mp,canon(rm))
    except Exception as e:rm['error']=repr(e);put(mp,canon(rm));raise
if __name__=='__main__':main()
