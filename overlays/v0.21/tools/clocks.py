"""Localize clock/ID exceptions without using future batch-wide filters on decisions."""
from base21 import *
import engine as e,numpy as np,time,zlib
from isal import igzip
def counts(v):return [v['stats'][j] for j in (18,19,20,22,24,16)]
def scan(a,fn,v,prev):
 s=np.zeros(11,'<i8');b=np.zeros(3700,'<i8')
 if prev:
  data=e.path(a,prev,'book').read_bytes();ck(digest(data)==prev['book_hash'],'prev')
  s[:4]=np.frombuffer(zlib.decompress(data),'<i8')[[3,2,5,4]]
 f=batch(a,v['i']);ck(sha(f)==v['raw'],'hash')
 snap=0 if prev else e.snapms(f)
 with igzip.open(f,'rb') as g:
  tail=b''
  while True:
   x=g.read(2**20)
   if not x:break
   x=tail+x;l=x.rfind(b'\n')+1;tail=x[l:]
   if l:
    k=fn(x[:l]+b'\0'*128,l,s.ctypes.data,b.ctypes.data,v['ref'],snap)
    ck(not k,'projection '+str(k))
 ck(not tail and s[10]==sum(v['stats'][2:4]) and s[4:10].tolist()==counts(v),'counts '+str(v['i'])+' '+str(s[4:10])+' '+str(counts(v)))
 return b.astype('u1').tobytes()
def run(a):
 root=a/'clocks';root.mkdir(exist_ok=True)
 fn=e.ct.CDLL(str(a/'clocks.dll')).masks;fn.argtypes=[e.C,e.I,e.V,e.V,e.I,e.I];fn.restype=e.ct.c_int
 rows=[r for r in plan(a) if r['eligible']];done={}
 while True:
  finished=(a/'qa_done').exists();last=None
  for r in rows:
   i=r['i'];f=e.path(a,r,'json')
   if i not in done:
    if not f.exists():last=None;continue
    if i!=r['root'] and not last:continue
    v=load(f);out=root/f'{i:04d}.bin'
    if any(counts(v)) and not out.exists():e.atomic(out,scan(a,fn,v,None if i==r['root'] else last))
    done[i]=v
   last=done[i]
  if finished or len(done)==2964 or '--once' in sys.argv:break
  time.sleep(12)
if __name__=='__main__':run(Path(sys.argv[1]))
