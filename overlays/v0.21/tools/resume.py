"""Offline restart. Never acquires data. Sole writer for a given state tree."""
from base21 import *
import engine,engine_cents,shadow
def run(a):
 (a/'state').mkdir(exist_ok=True);engine_cents.setup(a);prev=None;hit=new=0
 for r in plan(a):
  if not r['eligible']:continue
  i=r['i'];v=engine if i<2328 else engine_cents
  if i==r['root']:prev=None
  if (a/'pause_offline').exists():print('PAUSED',i);return
  if not batch(a,i).is_file():print('WAITING_RAW',i);return
  if i==2669:
   ck(prev is None,'isolated root')
   f=engine.path(a,r,'json')
   if not f.exists():
    # Strict engine should reject at first depth. Never make a failed root available as a valid chain.
    try:v.replay(a,r,None)
    except ValueError as ex:
     ck('schema/book line 118 record 24798' in str(ex),'unexpected cause')
     log(a/'replay.jsonl',dict(i=i,status='FAILED',reason=str(ex),engine=v.engine))
    else:raise ValueError('strict result changed')
    ck('--install-qa' in sys.argv,'provide --install-qa for isolated QA replay');shadow.run(a);engine_cents.setup(a);new+=1
   else:hit+=1
   info=load(f);ck(info['quarantine'] and info['raw']==r['ident']['batch_sha256'] and info['parent'] is None,'shadow')
   for k in ['book','grid']:ck(sha(engine.path(a,r,k))==info[k+'_hash'],'quarantine checkpoint')
   prev=None
  else:
   prev0=engine_cents.cached(a,r,prev)
   if prev0:prev=prev0;hit+=1
   else:
    prev=v.replay(a,r,prev);new+=1;log(a/'replay.jsonl',dict(i=i,status=prev['status'],engine=v.engine))
 ck(hit+new==2964,'coverage')
 print(json.dumps(dict(checkpoints=hit,executed=new,quarantined=1,authority=0)))
if __name__=='__main__':run(Path(sys.argv[1]))
