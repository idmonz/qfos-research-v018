"""Resumable immutable REST/ZIP raw collector with reproducible canonical projection.
No credentials. Historical funding marks obtained from settlement REST only.
Use --market carry for spot, perp, mark, funding; --market perp for 8-asset data.
"""
import argparse,json,pathlib,urllib.parse,time,datetime
import numpy as np
from collect import canon,sha,put,load,SY
from archive_v10 import archive_url,periods,mirror,read_klines,fetch
from replay import ms,D,arrays
FAPI='https://fapi.binance.com';SPOT='https://api.binance.com'

def request(symbol,kind,start,end,limit=1000):
    base=SPOT if kind=='spot' else FAPI;path={'spot':'/api/v3/klines','perp':'/fapi/v1/klines','mark':'/fapi/v1/markPriceKlines','f':'/fapi/v1/fundingRate'}[kind];p=dict(symbol=symbol,startTime=start,endTime=end,limit=limit)
    if kind!='f':p['interval']='1d'
    return base+path+'?'+urllib.parse.urlencode(p)

def get_page(root,m,url,symbol,kind,t,e,fetcher=fetch):
    name=sha(url.encode())+'.json';p=root/'raw'/name;rec=m['pages'].get(name)
    if rec:
        b=p.read_bytes()
        if rec['sha256']!=sha(b) or rec['url']!=url:raise ValueError('raw page changed')
    else:
        b=fetcher(url);a=json.loads(b)
        if not isinstance(a,list) or not a:raise ValueError('empty/error page')
        if p.exists() and p.read_bytes()!=b:raise ValueError('unregistered raw conflict')
        put(p,b);m['pages'][name]=dict(url=url,sha256=sha(b),bytes=len(b),rows=len(a),symbol=symbol,kind=kind,start=t,end=e);put(root/'manifest.json',canon(m))
    a=json.loads(b)
    if not isinstance(a,list) or len(a)!=m['pages'][name]['rows']:raise ValueError('page schema')
    return a

def normalize(root,m):
    out={s:{kind:[] for kind in m['kinds']} for s in m['symbols']};S,E=ms(m['start']),ms(m['end']);grid=list(range(S,E+1,D))
    def add(s,kind,rows,start=None,end=None):
        for r in rows:
            if kind=='f':
                if r['symbol']!=s:raise ValueError('funding symbol')
                t=int(r['fundingTime']);row=[t,float(r['fundingRate']),None if r.get('markPrice') in ('',None) else float(r['markPrice'])]
            else:
                if len(r)!=12:raise ValueError('price schema')
                t=int(r[0]);close=int(r[6]);
                if close!=t+D-1:raise ValueError('close boundary')
                row=[t,*[float(r[i]) for i in (1,2,3,4)],*[float(r[i]) for i in (7,10)] ] if kind=='perp' else [t,*[float(r[i]) for i in (1,2,3,4)]]
            if start is not None and not start<=t<=end:raise ValueError('raw page interval')
            if S<=t<=E:out[s][kind].append(row)
    for name,p in m['pages'].items():
        if pathlib.Path(name).name!=name:raise ValueError('page path')
        b=(root/'raw'/name).read_bytes()
        if sha(b)!=p['sha256'] or len(b)!=p['bytes']:raise ValueError('raw sha')
        a=json.loads(b)
        if len(a)!=p['rows']:raise ValueError('raw length')
        add(p['symbol'],p['kind'],a,p['start'],p['end'])
    for p in m['archives']:
        rec=p['record'];d=root/'archives'
        if any(pathlib.Path(rec[x]).name!=rec[x] for x in ('file','checksum')):raise ValueError('archive path')
        body=(d/rec['file']).read_bytes();c=(d/rec['checksum']).read_bytes()
        if sha(body)!=rec['sha256'] or sha(c)!=rec['checksum_sha256']:raise ValueError('archive identity')
        rows=read_klines(body,c,rec['url'].rsplit('/',1)[-1]);add(p['symbol'],p['kind'],rows)
    for s,records in out.items():
        for kind,rows in records.items():
            rows.sort(key=lambda r:r[0]);t=[r[0] for r in rows]
            if kind!='f' and t!=grid:raise ValueError('calendar gap/overlap '+s+' '+kind)
            if kind=='f' and (not t or t[0]>S+D/3+60000 or t[-1]<E-D/3-60000 or any(not 0<b-a<=D/3+60000 for a,b in zip(t,t[1:]))):raise ValueError('funding gap heuristic '+s)
    return out

def collect_v10(out,start,end,symbols,market='perp',mode='rest',fetcher=fetch):
    root=pathlib.Path(out);root.mkdir(parents=True,exist_ok=True);(root/'raw').mkdir(exist_ok=True);mp=root/'manifest.json';S,E=ms(start),ms(end)
    if E+D > int(datetime.datetime.now(datetime.timezone.utc).timestamp()*1000):raise ValueError('final daily bar not closed')
    if E<=S or len(set(symbols))!=len(symbols) or not symbols or market not in ('perp','carry') or mode not in ('rest','archive'):raise ValueError('spec')
    kinds=['perp','f'] if market=='perp' else ['spot','perp','mark','f'];cfg=dict(start=start,end=end,symbols=list(symbols),market=market,mode=mode,kinds=kinds)
    m=load(mp) if mp.exists() else dict(**cfg,status='INCOMPLETE',authority=0,pages={},archives=[])
    if any(m[k]!=v for k,v in cfg.items()):raise ValueError('immutable dataset config mismatch')
    m['status']='INCOMPLETE';m.pop('error',None);put(mp,canon(m))
    try:
        for s in symbols:
            for kind in kinds:
                if mode=='archive' and kind!='f':
                    for period in periods(start,end):
                        url=archive_url(s,'spot' if kind=='spot' else 'futures/um','markPriceKlines' if kind=='mark' else 'klines',period);rec=mirror(root/'archives',url,fetcher);a=dict(symbol=s,kind=kind,record=rec)
                        if a not in m['archives']:m['archives'].append(a);put(mp,canon(m))
                    continue
                t=S
                while t<=E:
                    e=min(E,t+900*D-1) if kind!='f' else E
                    a=get_page(root,m,request(s,kind,t,e),s,kind,t,e,fetcher)
                    if kind!='f':
                        if len(a)==1000:raise ValueError('kline truncation')
                        t=e+1
                    else:
                        last=int(a[-1]['fundingTime'])
                        if not t<=last<=e:raise ValueError('fund cursor')
                        if len(a)<1000 or last==e:break
                        t=last+1
        d=normalize(root,m);b=canon(d);put(root/'projection.json',b);m['projection_sha256']=sha(b);m['dataset_id']=sha(canon({**cfg,'pages':m['pages'],'archives':m['archives'],'projection_sha256':m['projection_sha256']}));m['status']='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED';put(mp,canon(m));return m
    except Exception as e:m['error']=repr(e);put(mp,canon(m));raise

def verify_dataset(root):
    root=pathlib.Path(root);m=load(root/'manifest.json')
    if m['status']!='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED':raise ValueError('collection incomplete')
    d=normalize(root,m);b=canon(d);cfg={k:m[k] for k in ('start','end','symbols','market','mode','kinds','pages','archives','projection_sha256')}
    if b!=(root/'projection.json').read_bytes() or sha(b)!=m['projection_sha256'] or sha(canon(cfg))!=m['dataset_id']:raise ValueError('dataset identity')
    return {s:d[s] for s in m['symbols']},m

def perp_input(d):
    return {s:{'k':[r[:6] for r in v['perp']],'f':v['f']} for s,v in d.items()},np.array([[r[6] for r in v['perp']] for v in d.values()]).T

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out');p.add_argument('--start',default='2023-07-01');p.add_argument('--end',default='2026-12-01');p.add_argument('--symbols',nargs='+');p.add_argument('--market',choices=['perp','carry'],default='perp');p.add_argument('--mode',choices=['rest','archive'],default='rest');a=p.parse_args();collect_v10(a.out,a.start,a.end,a.symbols or (SY if a.market=='perp' else SY[:2]),a.market,a.mode)
