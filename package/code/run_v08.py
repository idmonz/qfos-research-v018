"""Research runs, raw-derived dataset verification and full compressed ledgers."""
import argparse, pathlib, gzip, json, hashlib,csv,os
from collect import canon,sha,put,load,project
from replay import replay,static_replay
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('dataset');ap.add_argument('output');ap.add_argument('--start',default='2024-01-01');ap.add_argument('--mode',choices=['static','c3'],default='static');ap.add_argument('--loo',action='store_true');a=ap.parse_args();inp=pathlib.Path(a.dataset);out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
    m=load(inp/'manifest.json')
    if m['status']!='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED':raise ValueError('input status')
    data=project(inp,m);body=canon(data)
    if sha(body)!=m['projection_sha256'] or body!=(inp/'projection.json').read_bytes():raise ValueError('projection identity')
    identity=dict(start=m['start'],end=m['end'],symbols=m['symbols'],pages=m['pages'],projection_sha256=m['projection_sha256'])
    if sha(canon(identity))!=m['dataset_id']:raise ValueError('dataset identity')
    # Canonical JSON sorts keys; restore frozen order before rank tie breaking.
    data={s:data[s] for s in m['symbols']};symbols=list(data);groups={'ALL':symbols,'A':symbols[:4],'B':symbols[4:]};
    if a.mode=='c3':groups={'ALL':symbols}
    if a.loo:groups.update({f'LOO_{s}':[x for x in symbols if x!=s] for s in symbols})
    codehash={p.name:sha(p.read_bytes()) for p in (ROOT/'code').glob('*.py')};specsha=sha((ROOT/'specs/C4_reconstruction_spec.json').read_bytes());rm={'status':'INCOMPLETE','dataset_id':m['dataset_id'],'code':codehash,'spec_sha256':specsha,'mode':a.mode,'start':a.start,'end':m['end'],'authority':0,'runs':[]};mp=out/'run_manifest.json';put(mp,canon(rm));summary=[]
    try:
        for group,sy in groups.items():
            for cost,lag in ([(10,0)] if group.startswith('LOO') else [(0,0),(10,0),(20,0),(40,0),(10,1)]):
                config=dict(group=group,symbols=sy,cost=cost,lag=lag,mode=a.mode,start=a.start,end=m['end'],dataset_id=m['dataset_id'],code=codehash,spec=specsha);rid=sha(canon(config));name=f'{group}_{cost}_{lag}_{rid[:12]}.json.gz';p=out/name
                r=(static_replay if a.mode=='static' else replay)({s:data[s] for s in sy},cost,lag,a.start,m['end']);b=gzip.compress(canon(r),mtime=0);put(p,b);rm['runs'].append(dict(config=config,result_id=rid,file=name,sha256=sha(b),ledger_rows=sum(len(x) for x in r['ledger'].values())));put(mp,canon(rm));
                for model,metrics in r['metrics'].items():summary.append(dict(group=group,cost=cost,lag=lag,model=model,**metrics))
        put(out/'summary.json',canon(summary));rm['status']='HISTORICAL_REPLAY_EXECUTED_NOT_PROMOTED';rm['summary_sha256']=sha((out/'summary.json').read_bytes());put(mp,canon(rm))
    except Exception as e:rm['error']=repr(e);put(mp,canon(rm));raise
if __name__=='__main__':main()
