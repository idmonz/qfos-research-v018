"""Read-only trade equivalence using a single public UTC day and one R2 batch at a time.
Only compare complete id ranges. Report unmatched spans and partial exchange days explicitly."""
from base21 import *
import ctypes as ct,zipfile,tempfile,time,numpy as np,os,collections
from isal import igzip
DAY=86400000
def setup(a):
 global reader
 reader=ct.CDLL(str(a/'compare.dll')).project
 reader.argtypes=[ct.c_char_p,ct.c_int64,ct.c_void_p,ct.c_int,ct.c_int];reader.restype=ct.c_int
def chunks(f,kind):
 tail=b'';out=np.empty((100000,3 if kind==2 else 5),dtype='<i8')
 while True:
  buf=f.read(2**20)
  if not buf:break
  block=tail+buf;end=block.rfind(b'\n')+1;tail=block[end:]
  ck(len(tail)<2**24,'overlong')
  if end:
   n=reader(block[:end]+b'\0'*1024,end,out.ctypes.data,len(out),kind)
   ck(n>=0,'decode '+str(n))
   if n:yield out[:n].copy()
 if tail:
  n=reader(tail+b'\n'+b'\0'*1024,len(tail)+1,out.ctypes.data,len(out),kind)
  ck(n>=0,'final line')
  if n:yield out[:n].copy()
def archive(a,dt,kind):
 tag='trades' if kind==1 else 'aggTrades'
 f=a/'vision'/tag/(dt+'.zip')
 ck((f.with_suffix('.CHECKSUM')).read_text().split()==[sha(f),f'BTCUSDT-{tag}-{dt}.zip'],'checksum')
 with zipfile.ZipFile(f) as z:
  ck(len(z.namelist())==1,'schema')
  with z.open(z.namelist()[0]) as g:
   for x in chunks(g,kind):yield x
def prepare(a,dt):
 tmp=a/'vision'/('archive'+str(os.getpid())+'.tmp')
 with tmp.open('wb') as g:
  last=0
  for x in archive(a,dt,1):
   ck(x[0,0]>last and (x[1:,0]>x[:-1,0]).all(),'archive id order')
   last=int(x[-1,0]);g.write(x.tobytes())
 return np.memmap(tmp,dtype='<i8',mode='r').reshape(-1,5)
def date(day):return datetime.date.fromordinal(719163+int(day)).isoformat()
def raw(a,r,old):
 f=batch(a,r['i']);ck(sha(f)==old['raw'],'raw')
 with igzip.open(f,'rb') as g:
  x=np.concatenate(list(chunks(g,0)))
 ck(len(x)==old['stats'][12] and x[:,3].sum()==old['stats'][27],'MARKET count/quantity')
 return x
def run(a,onetime=False,start=0,end=3008):
 setup(a);rows=plan(a);root=a/'archive_check';root.mkdir(exist_ok=True)
 dt0=None;v=None
 while True:
  done=(a/'qa_done').exists() and (a/'trades_done').exists()
  for r in rows:
   i=r['i'];dest=root/f'{i:04d}.json';f=a/'state'/dest.name
   if not start<=i<end or not r['eligible'] or dest.exists() or not f.exists():continue
   if not (done or onetime) and not (a/'vision/trades'/(date(r['coverage']['first_event_ms']//DAY)+'.zip')).exists():continue
   old=load(f);x=raw(a,r,old)
   # Timestamp here is transaction time, not dissemination time.
   days=x[:,1]//DAY
   receipt=dict(i=i,rows=len(x),compared=0,matched=0,extra_in_span=0,absent=0,different=0,missing_days=[],source=digest(x.tobytes()),spans=[])
   for day in np.unique(days):
    dt=date(day)
    if not (a/'vision/trades'/(dt+'.zip')).exists():
     receipt['missing_days'].append(dt);continue
    if dt0!=dt:
     if v is not None:v._mmap.close()
     v=prepare(a,dt);dt0=dt
    y=x[days==day];lo,hi=int(y[:,0].min()),int(y[:,0].max())
    ix=np.searchsorted(v[:,0],[lo,hi+1]);base=v[ix[0]:ix[1]]
    if np.array_equal(base,y):
     same=len(y);missing=extra=0
    else:
     common,l,j=np.intersect1d(y[:,0],base[:,0],return_indices=True)
     same=int((y[l]==base[j]).all(axis=1).sum());missing=len(y)-len(common);extra=len(base)-len(common)
    receipt['compared']+=len(y);receipt['matched']+=same;receipt['absent']+=missing;receipt['extra_in_span']+=extra;receipt['different']+=len(y)-same-missing
    receipt['spans'].append([dt,lo,hi,len(y),int(y[:,3].sum())])
   if not receipt['missing_days'] or done or onetime:save(dest,receipt)
  if done or onetime or all((root/f'{r["i"]:04d}.json').exists() for r in rows if r['eligible'] and start<=r['i']<end):break
  time.sleep(20)
 if v is not None:v._mmap.close()
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser();p.add_argument('a',type=Path);p.add_argument('--once',action='store_true');p.add_argument('--start',type=int,default=0);p.add_argument('--end',type=int,default=3008)
 args=p.parse_args();run(args.a,args.once,args.start,args.end)
