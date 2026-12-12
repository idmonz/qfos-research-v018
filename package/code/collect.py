"""Read-only Binance public REST acquisition; resumable raw-byte evidence. No credentials.
Run: python code/collect.py OUTPUT --start 2023-07-01 --end 2026-12-01
"""
import argparse, hashlib, json, pathlib, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime,timezone
from replay import ms,D
SY=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT','XRPUSDT','ADAUSDT','DOGEUSDT','LINKUSDT']
BASE='https://fapi.binance.com'
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def put(p,b):
    p=pathlib.Path(p);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_bytes(b);tmp.replace(p)
def load(p):return json.loads(pathlib.Path(p).read_bytes())
def collect(out,start,end):
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True);raw=out/'raw';raw.mkdir(exist_ok=True); mp=out/'manifest.json'; S,E=ms(start),ms(end)
    if E<=S or E>int(time.time()*1000)-D:raise ValueError('end must be fully closed historical date')
    m=load(mp) if mp.exists() else dict(status='INCOMPLETE',start=start,end=end,symbols=SY,source=BASE,pages={},authority=0)
    if (m['start'],m['end'],m['symbols'],m['source'])!=(start,end,SY,BASE):raise ValueError('different dataset: choose new output')
    def save():put(mp,canon(m))
    def fetch(symbol,kind,t,e,limit):
        path='/fapi/v1/klines' if kind=='k' else '/fapi/v1/fundingRate';args=dict(symbol=symbol,startTime=t,endTime=e,limit=limit)
        if kind=='k':args['interval']='1d'
        url=BASE+path+'?'+urllib.parse.urlencode(args);name=f'{symbol}_{kind}_{t}_{e}.json';p=raw/name
        if name in m['pages']:
            info=m['pages'][name];b=p.read_bytes()
            if sha(b)!=info['sha256'] or url!=info['url']:raise ValueError('raw page integrity '+name)
        else:
            with urllib.request.urlopen(url,timeout=25) as response:b=response.read();status=response.status
            a=json.loads(b)
            if status!=200 or not isinstance(a,list):raise ValueError('unexpected response')
            if p.exists() and p.read_bytes()!=b:raise ValueError('unregistered raw page conflicts '+name)
            put(p,b);m['pages'][name]=dict(url=url,sha256=sha(b),bytes=len(b),rows=len(a),kind=kind,symbol=symbol,start=t,end=e);save();time.sleep(.25)
        a=json.loads(b)
        if not isinstance(a,list):raise ValueError('page type')
        return a
    m['status']='INCOMPLETE';m.pop('error',None);save()
    try:
        for s in SY:
            for kind in ['k','f']:
                t=S
                while t<=E:
                    e=min(E,t+900*D-1) if kind=='k' else E
                    a=fetch(s,kind,t,e,1000)
                    if kind=='k':
                        if len(a)==1000:raise ValueError('kline page truncation')
                        t=e+1
                    else:
                        if not a:raise ValueError('empty funding page before end')
                        last=int(a[-1]['fundingTime']);
                        if last<t or last>e:raise ValueError('funding cursor')
                        if len(a)<1000:break
                        t=last+1
        data=project(out,m);body=canon(data);put(out/'projection.json',body);m['projection_sha256']=sha(body);m['dataset_id']=sha(canon(dict(start=start,end=end,symbols=SY,pages=m['pages'],projection_sha256=m['projection_sha256'])));m['status']='COLLECTED_RAW_NOT_ECONOMICALLY_VALIDATED';save();return m
    except Exception as e:m['status']='INCOMPLETE';m['error']=repr(e);save();raise

def project(out,m):
    data={s:{'k':[],'f':[]} for s in m['symbols']};S,E=ms(m['start']),ms(m['end'])
    for name,p in sorted(m['pages'].items(),key=lambda x:(x[1]['symbol'],x[1]['kind'],x[1]['start'])):
        if pathlib.Path(name).name!=name:raise ValueError('invalid raw name')
        b=(pathlib.Path(out)/'raw'/name).read_bytes()
        if sha(b)!=p['sha256'] or len(b)!=p['bytes']:raise ValueError('raw sha mismatch')
        a=json.loads(b);s=p['symbol'];kind=p['kind'];
        if len(a)!=p['rows']:raise ValueError('raw rows mismatch')
        for r in a:
            if kind=='k':
                row=[int(r[0]),*[float(r[i]) for i in (1,2,3,4,7)]]
                if int(r[6])!=int(r[0])+D-1:raise ValueError('kline close boundary')
            else:
                if r['symbol']!=s:raise ValueError('wrong funding symbol')
                row=[int(r['fundingTime']),float(r['fundingRate']),None if r.get('markPrice') in ('',None) else float(r['markPrice'])]
            if not p['start']<=row[0]<=p['end']:raise ValueError('out-of-page event')
            data[s][kind].append(row)
    for s,d in data.items():
        if [x[0] for x in d['k']]!=list(range(S,E+1,D)):raise ValueError('bar gaps '+s)
        t=[x[0] for x in d['f']]
        if not t or any(b<=a for a,b in zip(t,t[1:])) or t[0]>S+D/3+60000 or t[-1]<E-D/3-60000:raise ValueError('funding coverage '+s)
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('--start',default='2023-07-01');p.add_argument('--end',default='2026-12-01');a=p.parse_args();collect(a.output,a.start,a.end)
