from pathlib import Path
import json,sys,subprocess as sp,os,hashlib,datetime,collections,re,shutil,concurrent.futures as cf
F=Path(__file__).resolve().parents[1]; W=F.parent; H=Path.home()
sys.path.insert(0,str(F/'inputs/QFOS_Consolidation_Foundation'))
import branch_inventory as bi
repos=dict(zip(('research','quant','lab','btc','fast','evidence'),bi.REPOS))
orig={'research':[W/'.qfos_v018_work/github'],'quant':[W/repos['quant']],'lab':[W/repos['lab'],W/'qfos_m3_v8_2_linux_tests'],'btc':[W/repos['btc'],H/'Desktop/btc_deterministic_trader'],'fast':[W/repos['fast']],'evidence':[]}
q21='e2c7c73b4384f78d8449a2f2bfb1e5db3697b61c'
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def save(p,x):
 p=F/p;p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf8')
def load(p):return json.loads((F/p).read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(cond,msg):
 if not cond:raise ValueError(msg)
def data(k):return load('census/'+repos[k]+'.json')['metadata']
def pr(k,num):return next(p for p in data(k)['prs'] if p['number']==num)
def remote(k):return 'https://github.com/idmonz/'+repos[k]+'.git'
def bare(k):return F/'private'/(k+'.git')
def dst(k):return F/'proof'/(k+'.git')
def refs(p):
 return dict(s.split(' ',1) for s in git(p,'for-each-ref','--format=%(refname) %(objectname)').splitlines())
def call(p,*args,allow=False):
 x=sp.run(['git','-c','core.longpaths=true','-c','core.fsmonitor=false','-c','core.hooksPath=NUL','-c','gc.auto=0','-C',str(p),*map(str,args)],capture_output=True,env=dict(os.environ,GIT_OPTIONAL_LOCKS='0',GIT_NO_REPLACE_OBJECTS='1',GIT_LFS_SKIP_SMUDGE='1',GIT_TERMINAL_PROMPT='0'))
 if x.returncode and not allow:raise RuntimeError((p.name,args[0],x.returncode,re.sub(r'https?://[^ ]+','URL',x.stderr.decode(errors='replace')[-390:])))
 return x
def git(p,*args,allow=False):return call(p,*args,allow=allow).stdout.decode(errors='replace').strip()
def branches(k):return {x['name']:x['sha'] for x in data(k)['branches']}
def put(n,s):p=F/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_text(s,encoding='utf8')
def read_tree(k,rev):return git(bare(k),'ls-tree','-r','--name-only',rev).splitlines()
def blob(k,rev,path):return call(bare(k),'show',rev+':'+path).stdout
def many(fn,workers=3,keys=None):
 with cf.ThreadPoolExecutor(workers) as pool:
  tasks={pool.submit(fn,k):k for k in (keys or repos)}
  for f in cf.as_completed(tasks):
   try:print(tasks[f],f.result(),flush=True)
   except Exception as ex:print(tasks[f],type(ex).__name__,str(ex)[:410],flush=True)

