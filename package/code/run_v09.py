"""Read verified v0.8 REST dataset, derive actual taker-buy quote from raw kline field 10.
Full gzip ledgers, factors, allocations, paired diagnostics. Research only.
"""
import argparse,pathlib,gzip,json
import numpy as np
from collect import canon,sha,put,load,project
from economic_replay import replay_economic

def verified_dataset(inp):
    inp=pathlib.Path(inp);m=load(inp/'manifest.json')
    if m['status']!='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED':raise ValueError('dataset not collected')
    d=project(inp,m);body=canon(d)
    if body!=(inp/'projection.json').read_bytes() or sha(body)!=m['projection_sha256']:raise ValueError('projection identity')
    identity={k:m[k] for k in ('start','end','symbols','pages','projection_sha256')}
    if sha(canon(identity))!=m['dataset_id']:raise ValueError('dataset identity')
    buys={s:[] for s in m['symbols']}
    for name,p in sorted(m['pages'].items(),key=lambda z:(z[1]['symbol'],z[1]['kind'],z[1]['start'])):
        if p['kind']=='k':
            for r in load(inp/'raw'/name):buys[p['symbol']].append((int(r[0]),float(r[10])))
    for s in buys:
        if [r[0] for r in buys[s]]!=[r[0] for r in d[s]['k']]:raise ValueError('taker timestamp alignment')
    return {s:d[s] for s in m['symbols']},np.array([[v for _,v in buys[s]] for s in m['symbols']]).T,m

def main():
    ap=argparse.ArgumentParser();ap.add_argument('dataset');ap.add_argument('output');ap.add_argument('--start',default='2024-01-01');ap.add_argument('--loo',action='store_true');a=ap.parse_args();d,b,m=verified_dataset(a.dataset);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True);root=pathlib.Path(__file__).resolve().parents[1];code={p.name:sha(p.read_bytes()) for p in (root/'code').glob('*.py')};spec=sha((root/'specs/C5_economic_spec.json').read_bytes());runs=[];summary=[];mp=out/'manifest.json';manifest=dict(status='INCOMPLETE',authority=0,dataset_id=m['dataset_id'],code=code,spec=spec,runs=runs);put(mp,canon(manifest))
    try:
        groups={'ALL':list(d)}
        if a.loo:groups.update({'LOO_'+s:[x for x in d if x!=s] for s in d})
        for g,sy in groups.items():
            for c,l in ([(10,0)] if g!='ALL' else [(0,0),(10,0),(20,0),(40,0),(10,1)]):
                cfg=dict(dataset_id=m['dataset_id'],code=code,spec=spec,group=g,symbols=sy,cost=c,lag=l,start=a.start,end=m['end']);rid=sha(canon(cfg));r=replay_economic({s:d[s] for s in sy},b[:,[list(d).index(s) for s in sy]],a.start,m['end'],c,l,g!='ALL');name=rid+'.json.gz';v=gzip.compress(canon(r),mtime=0);put(out/name,v);runs.append(dict(config=cfg,result_id=rid,file=name,sha256=sha(v),rows=sum(map(len,r['ledger'].values()))));summary.extend(dict(group=g,cost=c,lag=l,model=id,**x) for id,x in r['metrics'].items());put(mp,canon(manifest))
        put(out/'summary.json',canon(summary));manifest.update(status='HISTORICAL_REPLAY_NOT_PROMOTED',summary_sha256=sha((out/'summary.json').read_bytes()));put(mp,canon(manifest))
    except Exception as e:manifest['error']=repr(e);put(mp,canon(manifest));raise
if __name__=='__main__':main()
