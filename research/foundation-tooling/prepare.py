from common import *
import ast,posixpath
targets=load('targets.json')
extra={
 'btc12':['tests/fixtures/usdm_orders.json','tests/execution_crash_worker.py','tests/execution_v3_recovery_worker.py','tests/helpers.py','tests/test_strategy_risk.py','tests/fixtures/execution_v2_expectations.json','tests/fixtures/execution_v3_expectations.json','tests/fixtures/execution_integration_expectations.json','harness/roadmap_v1.json','harness/codex_goal_harness.py','contracts/qfos_dual_artifact_contract_v2.json','scripts/codex_goal_status_v0623.cmd','scripts/codex_plan_next_v0623.cmd','AGENTS.md','CODEX_LONG_HORIZON_GOAL.md'],
 'btc7':['contracts/btcusdc_maker_shadow_evidence_contract_v1.json'],
 'lab112':['configs/f2_foundation_readiness_gate_v1.json','configs/f2_cross_venue_pit_v1.json','scripts/sync_m3_r2_catalog.py','scripts/sync_m3_r2_catalog_v4.py','research/f2_repair_20261124/readiness.py','research/f2_repair_20261124/verify.py','src/qfos_lab/data_lake/m3_r2_manifest_v3.py','research/f2_first_week/verify_after_sync.py'],
 'fast7':['research/coinm_prospective_v1/contract.json','research/coinm_prospective_v1/event.schema.json'],
 'fast17':['fastbot/execution_gate.py','fastbot/delivery_carry/accounting.py','fastbot/carry/margin.py']}
def batches(p,h):
 proc=sp.Popen(['git','-C',str(p),'cat-file','--batch'],stdin=sp.PIPE,stdout=sp.PIPE)
 def get(f):
  proc.stdin.write((h+':'+f+'\n').encode());proc.stdin.flush();a=proc.stdout.readline().split()
  check(len(a)==3 and a[1]==b'blob','file '+f)
  b=proc.stdout.read(int(a[2]));proc.stdout.read(1)
  check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==a[0].decode(),'git id')
  return b,a[0].decode()
 return proc,get
def unit(k,n,tests):
 p=dst(k);h=pr(k,int(n))['head_sha'];u=k+n;src=F/'private/source'/u
 tree=set(git(p,'ls-tree','-r','--name-only',h).splitlines());todo=list(tests)+extra.get(u,[]);files={}
 proc,get=batches(p,h)
 def add(mod):
  for prefix in ['','src/','tests/','scripts/','automation/ops/']:
   for suffix in ['.py','/__init__.py']:
    f=prefix+mod+suffix
    if f in tree and f not in files:todo.append(f);return
 while todo:
  f=todo.pop()
  if f in files:continue
  if f not in tree:print('not present',u,f,flush=True);continue
  check(not re.search(r'(?i)holdout|sealed|/r6/|privat[e_]|secret|[.]env|credential',f),f)
  b,oid=get(f);files[f]=dict(git_blob=oid,sha256=digest(b))
  path=src/f;path.parent.mkdir(exist_ok=True,parents=True);path.write_bytes(b)
  if not f.endswith('.py'):continue
  for parent in Path(f).parents:
   name=(parent/'__init__.py').as_posix()
   if name in tree and name not in files:todo.append(name)
  for node in ast.walk(ast.parse(b)):
   if isinstance(node,ast.Import):
    for alias in node.names:add(alias.name.replace('.','/'))
   if isinstance(node,ast.ImportFrom):
    base=(node.module or '').replace('.','/')
    if node.level:base=posixpath.normpath(posixpath.join(posixpath.dirname(f),'../'*(node.level-1),base))
    add(base)
    for a in node.names:add(base+'/'+a.name)
 proc.stdin.close();proc.wait()
 return dict(repo=k,pr=int(n),sha=h,tests=tests,files=files)
def prepare():
 out={}
 for k,v in targets.items():
  for n,tests in v.items():
   u=k+n;out[u]=unit(k,n,tests);print(u,len(out[u]['files']),flush=True)
 save('review/units.json',out)
if __name__=='__main__':prepare()

