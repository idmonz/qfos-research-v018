import sys,pathlib,tempfile,unittest,json
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'code'))
from dataset_v11 import import_exports,verify,parse,compact,fnv,project
from collect import sha
from independent_v11 import interval_replay,t30
from evidence_v11 import stepdown,factor_diagnostic
from replay import ms,D
class R1(unittest.TestCase):
 def fixture(self):
  src=json.loads((P/'experiments/C6_actual_sample/structured_response.json').read_text());cfg=dict(start='2023-12-31',end='2024-01-05',evaluation_start='2024-01-01',assets=[]);a={}
  for s,x in src.items():
   k,f=x['perp'],x['f'];a[s]=dict(symbol=s,klines=k,funding=f);cfg['assets'].append(dict(symbol=s,page_id='fixture',bars=len(k),funding=len(f),sha256=[sha(compact(k)),sha(compact(f))],fnv=[fnv(k),fnv(f)]))
  return a,cfg
 def test_actual_sample_import_and_tamper(self):
  a,c=self.fixture()
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp);i=p/'input';i.mkdir();o=p/'out';m=p/'cfg.json';m.write_text(json.dumps(c))
   for s,r in a.items():(i/(s+'.json')).write_bytes(compact(r))
   x=import_exports(i,o,m);d,y=verify(o);self.assertEqual(x['dataset_id'],y['dataset_id']);self.assertEqual(len(d),2);self.assertEqual(x,import_exports(i,o,m));raw=o/'raw'/next(iter(x['records'].values()))['file'];raw.write_bytes(b'corrupt')
   with self.assertRaises(ValueError):verify(o)
   with self.assertRaises(ValueError):import_exports(i,o,m)
 def test_bad_hash(self):
  a,c=self.fixture();e=c['assets'][0];r=a[e['symbol']];r['klines'][0][1]='1'
  with self.assertRaises(ValueError):project(r,e,c)
 def test_html_markdown(self):
  a,c=self.fixture();r=next(iter(a.values()));self.assertEqual(parse(b'<script id="qfos-raw" type="application/json">'+compact(r)+b'</script>'),r);b='\n'.join('```json\n'+json.dumps(dict(symbol=r['symbol'],kind=k,offset=0,rows=r[k]))+'\n```' for k in ('klines','funding'));self.assertEqual(parse(b.encode()),r)
 def test_missing_mark(self):
  a,c=self.fixture();e=c['assets'][0];r=a[e['symbol']];f=r['funding'];f[-1]['markPrice']='';e['sha256'][1]=sha(compact(f));e['fnv'][1]=fnv(f)
  with self.assertRaises(ValueError):project(r,e,c)
 def test_stepdown(self):
  x=np.random.default_rng(8).normal(size=(300,4));x[:,0]+=.5;x[:,3]=0;r=stepdown(x,reps=300);self.assertTrue(all(a>=b for a,b in zip(r['p_stepdown'][:3],r['p_nominal'][:3])));self.assertIsNone(r['p_stepdown'][3]);self.assertEqual(r['authority'],0);self.assertLess(r['p_stepdown'][0],.05);self.assertEqual(r,stepdown(x,reps=300))
 def test_prefix(self):
  x=np.random.default_rng(2).normal(size=(300,5));y=x[:,0]*.3+x[:,1]*.2;f=factor_diagnostic(y,x);y[250:]+=100;g=factor_diagnostic(y,x);self.assertEqual(f['rolling'][:70],g['rolling'][:70])
 def test_interval(self):
  o=np.array([[100,50],[100,50],[110,45],[120,44]],float);f=np.array([[0,0],[.01,0],[0,0]]);w=np.tile([.3,-.3],(4,1));r=interval_replay(o,f,w,1);old=10000.
  for x in r:self.assertAlmostEqual(x[0],old+x[2]+x[3]-x[4]-x[5],places=8);old=x[0]
  self.assertGreater(r[-1,5],0);self.assertLess(r[0,3],0)
 def test_t30_ddof(self):
  ts=ms('2024-01-01');rng=np.random.default_rng(23);n=125;d={}
  for s in ('A','B'):
   c=100*np.exp(np.cumsum(rng.normal(.005,.05,n)));d[s]={'perp':[[ts+i*D,x,x,x,x,100.,50.] for i,x in enumerate(c)],'f':[]}
  a=t30(d,ts+80*D,0);b=t30(d,ts+80*D,1);self.assertEqual(a.shape,b.shape);self.assertGreater(np.max(abs(a-b)),0)
 def test_c7_full_panel(self):
  import gzip
  from c7_replay_v11 import signals,run_case,CMP
  d=json.loads(gzip.decompress((P/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz').read_bytes()))['data'];d={s:dict(perp=[r+[r[5]*.5] for r in x['k']],f=x['f']) for s,x in d.items()};r,f,b=run_case(signals(d,'2026-08-15'),10,0);self.assertEqual(len(r),52);self.assertEqual(f.shape,(108,5))
  for label,_,_ in CMP:
   np.testing.assert_allclose(r[label+'_risk_base'][:,7],r[label+'_risk_test'][:,7],atol=1e-12);np.testing.assert_allclose(r[label+'_gross_base'][:,6],r[label+'_gross_test'][:,6],atol=1e-12)
  for a in r.values():np.testing.assert_allclose(a[:,0],np.r_[10000,a[:-1,0]]+a[:,2]+a[:,3]-a[:,4]-a[:,5],atol=1e-8)
 def test_transfer_pending(self):
  from carry_transfer_v11 import Collateral
  a=Collateral(100,{'BTC':0});a.submit('BTC',50,3);self.assertEqual(a.equity(),100);self.assertFalse(a.margin_check({'BTC':10}));a.advance(2);self.assertFalse(a.margin_check({'BTC':10}));a.advance(3);self.assertTrue(a.margin_check({'BTC':50}));self.assertEqual(a.equity(),100)
  with self.assertRaises(ValueError):a.advance(2)
 def test_inventory(self):
  from registry_v11 import build
  x=build();self.assertEqual(sum(r['era']=='C7' for r in x['records']),260);self.assertFalse(x['global_trial_count_complete']);self.assertEqual(len(set(r['record_id'] for r in x['records'])),len(x['records']))
if __name__=='__main__':unittest.main()
