"""Local evidence chain, never a write to the Quant trial ledger. Missing identities remain null."""
from base21 import *
import gzip,orjson,csv,numpy as np,collections,functools
REG=B/'registry'
def csvrows(f):
 with f.open(encoding='utf-8-sig',newline='') as g:return list(csv.DictReader(g))
@functools.lru_cache(3)
def panel(name):
 with gzip.open(B/'results'/name) as g:return orjson.loads(g.read())
def h(x):return digest(canon(x)) if x is not None else None
def returns(L):return np.asarray(L,dtype='<f8')[:,1]
def walk(d,out):
 rows=[];seen={};previous='0'*64
 def add(group,uid,kind,model,case,source,params,split=None,ret=None,status=None,selection='UNKNOWN',contest=None,code=None,mechanism=None,sharpe=None):
  nonlocal previous
  key=group+'.'+uid
  if ret is not None:
   v=np.asarray(ret,dtype='<f8')
   ck(v.shape==(1065,) and np.isfinite(v).all(),'return shape')
   ret=digest(v.tobytes())
   sharpe=float(np.sqrt(365)*v.mean()/v.std(ddof=1)) if v.std(ddof=1)>0 else None
  ident=(h(split),ret);dup=seen.get(ident) if ret else None
  if ret:seen.setdefault(ident,key)
  r=dict(key=key,group=group,role=kind,status=status,selection=selection,contest=contest,model=model,case=case,source_hash=source,code_hash=code,mechanism=mechanism or group,mechanism_hash=h(mechanism or group),parameter_hash=h(params),allocator_hash=h(model),split_hash=h(split),cost_hash=h(case),return_sha256=ret,same_path_as=dup,annual_sharpe=sharpe,authority=0,previous=previous)
  previous=h(r);rows.append(r|dict(chain_hash=previous))
 cf=REG/'C8_integrated_trial_index.json';c8=load(cf)['records']
 c7ids={x['record_id'] for x in load(REG/'C7_integrated_trial_index.json')['records']}
 ck(len(c7ids)==684 and c7ids<={x['record_id'] for x in c8},'C7 subset')
 split='UTC open 2024-01-01 to terminal 2026-12-01|1065'
 for x in c8:
  k=x['era'];r=x['record'];cfg=json.loads(r['config_key']) if 'config_key' in r else r
  model=cfg.get('model',cfg.get('policy'));bp=cfg.get('cost',cfg.get('cost_bp'));lag=cfg.get('lag',cfg.get('lag_days'))
  case=f'{bp}bp_lag{lag}' if bp is not None and lag is not None else None
  kind='HISTORICAL_ATTEMPT';ret=None;window=cfg.get('window',cfg.get('phase'));code=None
  if k=='C7':
   ret=returns(panel(f'C7_full/{case}.json.gz')['ledger'][model]);window=split;code=sha(B/'code/c7_replay_v11.py')
   if '_risk_' in model or '_gross_' in model:kind='MATCHED_CONTROL'
  elif k=='C8_LOAO':
   kind='ROBUSTNESS_CONTROL';window=split;ret=returns(panel('C8_loao/'+r['excluded']+'.json.gz')[model])
  elif k=='C7_CARRY':kind='REFERENCE_ONLY'
  elif r.get('status')=='REPEAT_V07_SUMMARY':kind='REPLAY_ONLY'
  params={a:cfg[a] for a in ('model','policy','universe','cost','lag','target','excluded','group_or_excluded','phase','variant','ordinal_in_source') if a in cfg}
  add(k,x['record_id'],kind,model,case,x.get('source_sha256'),params or None,window,ret,r.get('status'),'UNKNOWN' if kind=='HISTORICAL_ATTEMPT' else 'NO',code=code)
 c9=REG/'C9_trial_delta.csv';data=panel('C9_local/ledger.json.gz')
 for r in csvrows(c9):
  case=r['case'];k=r['model'];v=r['variant'];c=r['classification']
  z=data[case];y=z['netting']['seg'] if v=='seg' else z['standard']['EQ1_SNAP' if v=='snap_boundary' else k]
  kind={'REPLICATION':'REPLAY_ONLY','NEW_EXPLORATORY':'HISTORICAL_ATTEMPT','EXPOSURE_OR_ACCOUNTING_ABLATION':'CONTROL'}[c]
  add('C9',r['id'],kind,k,case,sha(c9),[k,v],split,returns(y),c,'UNKNOWN' if kind=='HISTORICAL_ATTEMPT' else 'NO')
 for case,z in data.items():
  for k in ['net','conditional_net']:
   add('C9_LOCAL',case+'.'+k,'LOCAL_DIAGNOSTIC',k,case,sha(B/'results/C9_local/manifest.json'),[k],split,returns(z['netting'][k]),selection='NO')
 ix=REG/'C10_C12_local_cell_index_v018.csv'
 for r in csvrows(ix):
  m,c,k=r['model'],r['case'],r['cycle']
  if k=='C10':
   v=panel('C10_attribution/daily.json.gz')['panels'][m+'/'+c]['returns'][int(r['mask'])];kind='DEPENDENT_COALITION';script='c10_attribution'
  elif k=='C12':
   z=panel('C12_portfolio/daily.json.gz')['panels'][c];v=returns(z['rows'][z['names'].index(m)]);script='c12_portfolio'
   kind='MATCHED_CONTROL' if '__VS__' in m else 'REPLAY_ONLY' if m in ('EQ1','EQ2','FAM_EW') else 'HISTORICAL_ATTEMPT'
  else:
   v=returns(panel('C12B_execution/execution_daily.json.gz')[c][m.split('__')[0]]);kind='HISTORICAL_ATTEMPT';script='c12b_execution'
  add(k,r['local_cell_id'],kind,m,c,sha(REG/r['source_registry']),[m,r['mask']],split,v,r['scope'],'UNKNOWN' if kind=='HISTORICAL_ATTEMPT' else 'NO',code=sha(B/f'code/{script}.py'))
 for f in ['C11_candidate_registry.csv','C5_candidate_catalog.csv']:
  for r in csvrows(REG/f):
   add('CATALOG',r['id'],'BLOCKED' if 'BLOCK' in r['status'] else 'REFERENCE_ONLY',r.get('name',r['id']),None,sha(REG/f),r.get('hypothesis_rule',r.get('draft_hypothesis')),status=r['status'],selection='NO',mechanism=r.get('mechanism',r.get('family')))
 c13=P.parent/'v0.19/registry/C13_trial_delta.csv'
 for r in csvrows(c13):
  add('C13',r['cell_id'],'REPLAY_ONLY',r['symbol'],[r['bp_roundtrip_per_leg'],r['lag_days']],sha(c13),r,split,None,r['role'],'NO')
 panel.cache_clear()
 source=sha(Q/'source_manifest.json');raw={}
 for f in sorted(d.glob('daily_*.npz')):
  with np.load(f,allow_pickle=False) as z:
   c=f.stem[6:];raw[c]=dict(zip(z['names'],z['raw'][:,:,1]))
 for r in csvrows(Q/'trial_registry_delta.csv'):
  uid=r['trial_id'];tag=uid.split('.')[1:];s=r['status'];v=None;c=None;m=None;contest=None;sel='NO';clock=None;code=None
  if tag[0]=='daily':
   c,m=tag[1:];v=raw[c][m];clock=split;code=sha(Q/'tools/daily.py')
   if s=='CONTROL':kind='CONTROL'
   else:kind='RETURN_ATTEMPT';sel='LOCAL_CSCV_MEMBER';contest='ASTRA20.CSCV.'+c
  elif tag[0]=='compare':
   kind='CONTRAST';c=tag[1];m=tag[2];clock=split;code=sha(Q/'tools/daily.py')
  elif tag[0]=='carry':
   c=tag[1]+'bp_lag0';m='COINBASE_SPOT_PERP';v=returns(np.load(d/f'carry_{tag[1]}.npy'));clock=split;code=sha(Q/'tools/carry.py');kind='RETURN_ATTEMPT';sel='UNKNOWN'
  elif tag[0]=='micro':
   kind='BLOCKED' if 'BLOCKED' in s else 'NON_RETURN_STATE_TEST';m=tag[-1];clock='2026-11-04 239 minutes';code=sha(Q/'tools/micro.py')
  elif 'PARITY_BLOCKED' in s:kind='ABORTED'
  elif 'BLOCKED' in s:kind='BLOCKED'
  elif 'PARITY' in s or 'REPLAY' in s:kind='REPLAY_ONLY'
  else:kind='NON_RETURN_AUDIT'
  add('Q20',uid,kind,m,c,source,[sha(Q/'design.json'),tag],clock,v,s,sel,contest,code,r['lineage'])
 for i in range(17):
  add('QUANT_LEGACY',f'missing_{i+1:02d}','UNKNOWN_LEGACY_SLOT',None,None,sha(d/'quant_alpha_local_bootstrap_GLOBAL_TRIAL_STATISTICS_AND_POWER_V1.md'),None,status='UNRECONSTRUCTED_SHARPE',selection='MISSING_LEGACY')
 ck(len(rows)==len({r['key'] for r in rows}),'duplicate identifiers')
 with (out/'crosswalk.jsonl').open('xb') as f:
  for r in rows:f.write(canon(r)+b'\n')
 save(out/'crosswalk_receipt.json',dict(records=len(rows),groups=collections.Counter(r['group'] for r in rows),roles=collections.Counter(r['role'] for r in rows),selection=collections.Counter(r['selection'] for r in rows),same_path_links=sum(bool(r['same_path_as']) for r in rows),recovered_paths=sum(bool(r['return_sha256']) for r in rows),last=previous,sha256=sha(out/'crosswalk.jsonl'),c7_already_in_c8=len(c7ids),global_trial_count=None,DSR=None,protected_access=False,authority=0))
if __name__=='__main__':walk(*map(Path,sys.argv[1:]))
