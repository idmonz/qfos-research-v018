from pathlib import Path
import json,hashlib,sys,os,datetime
P=Path(__file__).resolve().parents[1]
R=P.parents[1]
B=R/'package'
Q=P.parent/'v0.20'
H=P/'receipts'
sys.path[:0]=[str(P/'prototype'),str(Q/'tools'),str(B/'code'),str(P.parent/'v0.19/tools')]
def ck(x,why):
 if not x:raise ValueError(why)
def sha(f):
 with open(f,'rb') as g:return hashlib.file_digest(g,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def canon(d):return json.dumps(d,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode()
def load(p):return json.loads(Path(p).read_bytes())
def save(p,x):
 p=Path(p);tmp=p.with_suffix(p.suffix+f'.{os.getpid()}.tmp');tmp.write_bytes(canon(x)+b'\n');os.replace(tmp,p)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def log(p,x):
 with open(p,'ab') as g:g.write(canon(dict(utc=now(),**x))+b'\n')
def plan(a):
 ck(sha(a/'pin.json')==load(H/'freeze.json')['pin_sha256'],'pin identity');return load(a/'pin.json')
def batch(a,i):return a/'raw'/f'{i:04d}.gz'
