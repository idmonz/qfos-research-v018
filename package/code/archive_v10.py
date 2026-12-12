"""Public Binance archive mirror. Immutable checksum-verified bytes, no auth.
Monthly files for closed months; daily files for partial month. No synthetic funding marks.
Collector does not assume archive fundingRate contains settlement mark: REST remains needed.
"""
import argparse,calendar,csv,datetime as dt,hashlib,io,json,pathlib,re,time,urllib.request,zipfile
from collect import canon,sha,put,load,SY
BASE='https://data.binance.vision/data'

def archive_url(symbol,market,kind,period,interval='1d'):
    if not re.fullmatch(r'[A-Z0-9]+',symbol) or market not in ('spot','futures/um') or kind not in ('klines','markPriceKlines','fundingRate') or (market=='spot' and kind!='klines'):raise ValueError('archive request')
    if not re.fullmatch(r'\d{4}-\d{2}(-\d{2})?',period):raise ValueError('date')
    frequency='monthly' if len(period)==7 else 'daily'
    if kind=='fundingRate':
        if frequency!='monthly':raise ValueError('funding archive monthly only')
        return f'{BASE}/{market}/{frequency}/{kind}/{symbol}/{symbol}-{kind}-{period}.zip'
    if interval not in ('1d','1m','1h'):raise ValueError('interval')
    return f'{BASE}/{market}/{frequency}/{kind}/{symbol}/{interval}/{symbol}-{interval}-{period}.zip'

def verify_zip(body,checksum,filename):
    parts=checksum.decode('ascii').strip().split();expected=parts[0].lower() if parts else ''
    if len(parts)!=2 or parts[1].lstrip('*')!=filename or not re.fullmatch(r'[0-9a-f]{64}',expected) or sha(body)!=expected:raise ValueError('checksum/filename mismatch')
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names=z.namelist()
        if len(names)!=1 or pathlib.PurePosixPath(names[0]).name!=names[0] or not names[0].endswith('.csv') or z.testzip() is not None:raise ValueError('archive structure')
        raw=z.read(names[0]);return raw,expected

def fetch(url,timeout=25):
    with urllib.request.urlopen(url,timeout=timeout) as r:
        if r.status!=200:raise ValueError('HTTP')
        return r.read()

def mirror(out,url,fetcher=fetch):
    out=pathlib.Path(out);out.mkdir(parents=True,exist_ok=True);filename=url.rsplit('/',1)[-1];key=sha(url.encode())[:16];mp=out/f'{key}.json';zpath=out/f'{key}_{filename}';cpath=out/f'{key}_{filename}.CHECKSUM'
    if mp.exists():
        m=load(mp);raw,h=verify_zip(zpath.read_bytes(),cpath.read_bytes(),filename)
        if m['url']!=url or h!=m['sha256'] or sha(raw)!=m['csv_sha256']:raise ValueError('immutable archive conflict')
        return m
    checksum=fetcher(url+'.CHECKSUM');body=fetcher(url);raw,h=verify_zip(body,checksum,filename)
    if (zpath.exists() and zpath.read_bytes()!=body) or (cpath.exists() and cpath.read_bytes()!=checksum):raise ValueError('unregistered archive differs')
    put(zpath,body);put(cpath,checksum);m=dict(url=url,sha256=h,csv_sha256=sha(raw),checksum_sha256=sha(checksum),rows=sum(1 for _ in csv.reader(io.StringIO(raw.decode('utf-8-sig')))),file=zpath.name,checksum=cpath.name);put(mp,canon(m));return m

def normalized_timestamp(v):
    t=int(v)
    if t>=10**15:
        if t%1000:raise ValueError('non-integral millisecond timestamp')
        t//=1000
    if not 10**12<=t<10**14:raise ValueError('unsupported timestamp')
    return t

def read_klines(body,checksum,filename,interval_ms=86400000):
    raw,_=verify_zip(body,checksum,filename);rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))));out=[]
    if rows and rows[0][0].lower().replace('_','') in ('opentime','open time'):rows=rows[1:]
    for r in rows:
        if len(r)!=12:raise ValueError('kline columns')
        rr=r.copy();rr[0]=normalized_timestamp(r[0]);close=int(r[6]);rr[6]=close//1000 if close>=10**15 else close
        if rr[6]!=rr[0]+interval_ms-1:raise ValueError('close boundary')
        out.append(rr)
    if not out or any(b[0]-a[0]!=interval_ms for a,b in zip(out,out[1:])):raise ValueError('archive calendar')
    return out

def periods(start,end):
    a,b=dt.date.fromisoformat(start),dt.date.fromisoformat(end)
    if b<a:raise ValueError('range')
    t=a
    while t<=b:
        last=t.replace(day=calendar.monthrange(t.year,t.month)[1]);full=t.day==1 and last<=b
        yield t.strftime('%Y-%m') if full else t.isoformat()
        t=(last if full else t)+dt.timedelta(days=1)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('out');ap.add_argument('--start',default='2023-07-01');ap.add_argument('--end',default='2026-12-01');ap.add_argument('--symbols',nargs='+',default=SY);ap.add_argument('--market',default='futures/um');ap.add_argument('--kind',default='klines');a=ap.parse_args();out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);m=dict(status='INCOMPLETE',authority=0,records=[],errors=[],start=a.start,end=a.end)
    if a.kind=='fundingRate':raise ValueError('funding settlement marks require REST; archive mirror via explicit mirror(url)')
    for s in a.symbols:
        for p in periods(a.start,a.end):
            url=archive_url(s,a.market,a.kind,p)
            try:m['records'].append(mirror(out,url));time.sleep(.15)
            except Exception as e:m['errors'].append(dict(url=url,error=repr(e)));put(out/'collection.json',canon(m));raise
            put(out/'collection.json',canon(m))
    m['status']='CHECKSUM_VERIFIED_ARCHIVES_NOT_REPLAYED';put(out/'collection.json',canon(m))
if __name__=='__main__':main()
