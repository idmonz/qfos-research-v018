"""Verify unit migration and the problematic depth update with independent Decimal and dict."""
from base21 import *
from decimal import Decimal as D
from isal import igzip
import numpy as np,zlib,engine_cents as ec,tempfile,shutil,orjson
def read(a,i,ext):
 return np.frombuffer(zlib.decompress((a/'state'/f'{i:04d}.{ext}').read_bytes()),'<i8').copy()
def book(a,i):
 v=read(a,i,'book');k=100//load(a/'state'/f'{i:04d}.json').get('price_scale',10)
 return {int(p)*k:int(q) for p,q in v[8:].reshape(-1,2)}
def run(a):
 ec.setup(a);rows=plan(a)
 with tempfile.TemporaryDirectory(dir=a) as td:
  tmp=Path(td);(tmp/'state').mkdir();(tmp/'raw').mkdir()
  p=load(a/'state/2326.json')
  shutil.copyfile(a/'state/2326.book',tmp/'state/2326.book')
  shutil.copyfile(batch(a,2327),batch(tmp,2327))
  v=ec.replay(tmp,rows[2327],p)
  old=read(a,2327,'grid').reshape(-1,24);old[:,13:15]*=10
  ck(np.array_equal(old.ravel(),read(tmp,2327,'grid')) and book(a,2327)==book(tmp,2327),'conversion')
 b=book(a,2327);sub=positive=0;special=False;events=0
 ck(sha(batch(a,2328))==rows[2328]['ident']['batch_sha256'],'raw')
 with igzip.open(batch(a,2328),'rb') as fh:
  for line,x in enumerate(fh,1):
   if b'"depthUpdate"' not in x:continue
   event=orjson.loads(x)['event'];events+=1
   for side,sign in [('b',-1),('a',1)]:
    for px,q in event[side]:
     price=D(px)*100*sign;size=D(q)*1000
     ck(int(price)==price and int(size)==size,'precision')
     p=int(price)
     if p%10:
      sub+=1;positive+=int(size>0)
      if line==434091 and abs(p)==5708683 and not size:special=True
     if size:b[p]=int(size)
     else:b.pop(p,None)
 ck(special and b==book(a,2328),'decimal dictionary')
 out=dict(migration_batch=2327,all_grid_and_book_equal=True,decimal_batch=2328,depth_events=events,all_end_levels_equal=len(b),sub_tenth_changes=sub,positive_sub_tenth=positive,zero_delete_confirmed=special)
 print(out);save(H/'precision.json',out)
if __name__=='__main__':run(Path(sys.argv[1]))
