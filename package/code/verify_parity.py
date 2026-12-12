"""Full synthetic row-wise parity against archived C3 JS, plus synthetic LOO plumbing.
No actual historical market claims."""
import gzip,json,pathlib,sys,subprocess,tempfile, numpy as np
from replay import replay,static_replay
ROOT=pathlib.Path(__file__).resolve().parents[1];out=ROOT/'experiments'/'SYNTHETIC_parity';out.mkdir(exist_ok=True)
x=json.load(gzip.open(ROOT/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz'));data=x['data'];start='2026-08-15';end='2026-12-01';results=[]
with tempfile.TemporaryDirectory() as td:
 p=pathlib.Path(td)/'data.json';p.write_text(json.dumps(data));js=ROOT/'legacy_v07/code/research_core.mjs'
 for cost,lag in [(10,0),(20,0),(40,0),(10,1)]:
  script=f'import {{replay}} from {json.dumps(js.as_uri())};import fs from "node:fs";console.log(JSON.stringify(replay(JSON.parse(fs.readFileSync({json.dumps(str(p))})),{cost},{lag},"{start}","{end}",true)))'
  j=json.loads(subprocess.check_output(['node','--input-type=module','-e',script]));py=replay(data,cost,lag,start,end);errs={};rows=0;vals=0
  for m,rr in py['ledger'].items():
   assert len(rr)==len(j['ledger'][m]);rows+=len(rr)
   for a,b in zip(rr,j['ledger'][m]):
    for k,v in a.items():
     e=np.abs(np.asarray(v)-np.asarray(b[k]));errs[k]=max(errs.get(k,0),float(e.max()));vals+=e.size
  met=max(abs(v-j['metrics'][m][k]) for m,d in py['metrics'].items() for k,v in d.items());diag=max(float(np.max(np.abs(np.asarray(a['b'])-b['b']))) for a,b in zip(py['diag'],j['diag']));sherr=max(abs(a['ret']-b['ret']) for m in py['shadow_labels'] for a,b in zip(py['shadow_labels'][m],j['shadow_labels'][m]));assert errs['t']==0 and all(v<1e-7 for k,v in errs.items() if k!='t') and met<1e-7 and diag<1e-9 and sherr<1e-9
  results.append(dict(cost=cost,lag=lag,rows=rows,scalar_comparisons=vals,max_abs=errs,max_metric_error=met,max_budget_error=diag,max_shadow_label_error=sherr));(out/f'py_{cost}_{lag}.json.gz').write_bytes(gzip.compress(json.dumps(py,separators=(',',':')).encode(),mtime=0))
loo=[]
for s in data:
 r=static_replay({k:v for k,v in data.items() if k!=s},10,0,start,end);loo.append(dict(excluded=s,remaining=7,rows=sum(len(v) for v in r['ledger'].values()),metrics=r['metrics']))
(out/'loo_SYNTHETIC.json').write_text(json.dumps(loo,indent=2));res=dict(status='PASS_SYNTHETIC_ONLY',rows=sum(r['rows'] for r in results),scalar_comparisons=sum(r['scalar_comparisons'] for r in results),cases=results,loo_runs=len(loo),loo_ledger_rows=sum(r['rows'] for r in loo));(out/'parity_summary.json').write_text(json.dumps(res,indent=2));print(json.dumps({k:v for k,v in res.items() if k!='cases'},indent=2));print('max NAV',max(r['max_abs']['nav'] for r in results))
