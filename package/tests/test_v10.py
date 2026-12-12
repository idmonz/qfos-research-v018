import sys,pathlib,unittest,gzip,json,tempfile,io,zipfile,urllib.parse
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'code'))
from conditional_v10 import beta_project,budgets,rank_buffer,fit_hmm,hmm_predict,soft_state_budget,market_budget
from replay_v10 import replay_v10,PAIRS
from audit_carry_sample import audit
from carry_margin_v10 import replay_margin
from execution_v10 import Replay,inventory_quote
from alternative_v10 import put_spread_terminal,event_asof
from evidence_v10 import simultaneous_ci,global_gate
from archive_v10 import verify_zip,mirror,read_klines,normalized_timestamp,periods
from collect import sha,canon,put
from dataset_v10 import collect_v10,verify_dataset
from risk_gate_v10 import research_gate
class C6(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=json.loads(gzip.decompress((P/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz').read_bytes()))['data'];d=cls.d
  cls.buy=np.array([[r[5]*(.5+.15*np.sin(i*.19+j*.7)) for j,r in enumerate([d[s]['k'][i] for s in d])] for i in range(len(next(iter(d.values()))['k']))]);cls.r=replay_v10(d,cls.buy,'2026-08-15','2026-12-01');cls.lag=replay_v10(d,cls.buy,'2026-08-15','2026-12-01',10,1)
 def test_models_accounting(self):
  self.assertEqual(len(self.r['metrics']),41)
  self.assertTrue(len(canon(self.r))>0)
  for rows in self.r['ledger'].values():
   old=10000.
   for r in rows:self.assertAlmostEqual(r['nav'],old+r['price']+r['fund']-r['fee'],places=8);self.assertLessEqual(r['gross'],1+1e-10);old=r['nav']
   self.assertEqual(sum(abs(x) for x in rows[-1]['q']),0.)
 def test_match(self):
  for a,b in PAIRS:
   for x,y in zip(self.r['ledger'][a],self.r['ledger'][b]):self.assertAlmostEqual(x['forecast_vol'],y['forecast_vol'],places=12)
 def test_full_lag(self):
  for x in self.lag['diag'][:-1]:
   self.assertEqual(x['t']-x['source'],86400000)
   if x['history_end'] is not None:self.assertLessEqual(x['history_end'],x['source']-86400000)
   if x['hmm_fit_source'] is not None:self.assertLess(x['hmm_fit_source'],x['source'])
 def test_beta(self):
  rng=np.random.default_rng(42);R=rng.normal(size=(60,8));w=np.arange(8)-3.5;p,b=beta_project(w,R);self.assertAlmostEqual(p.sum(),0,places=10);self.assertAlmostEqual(p@b,0,places=10);self.assertLessEqual(abs(p).sum(),abs(w).sum()+1e-12)
  for r in self.r['ledger']['RESID_BN']:self.assertLess(abs(r['beta_exposure']),1e-9)
 def test_sparse(self):
  rng=np.random.default_rng(1);H=rng.normal(size=(60,5));H[:,4]=0;H[0,4]=1;A=np.ones_like(H,bool);A[1:,4]=False;b=budgets(H,A);self.assertEqual(b['safe'][4],0);self.assertTrue(np.all(b['safe']<=.25));self.assertLessEqual(b['safe'].sum(),1)
 def test_rank(self):
  w=rank_buffer(np.arange(8));v=rank_buffer([0,1,2,3,4,7,5,6],w);self.assertEqual(v[6],.25);self.assertAlmostEqual(v.sum(),0)
 def test_hmm_prefix(self):
  x=np.random.default_rng(3).normal(size=(160,2));m=fit_hmm(x[:120]);a=hmm_predict(m,x[120:]);y=x.copy();y[140:]+=100;b=hmm_predict(m,y[120:]);np.testing.assert_allclose(a[:20],b[:20]);np.testing.assert_allclose(a.sum(1),1)
 def test_market_fallback(self):
  np.testing.assert_allclose(market_budget(np.ones((100,5)),np.zeros(100,int),[1,0]),np.ones(5)/5)
  np.testing.assert_allclose(soft_state_budget(np.ones((60,5)),np.tile([.5,.5],(60,1)),[.5,.5]),np.ones(5)/5)
 def test_factor_evidence(self):
  self.assertEqual(len(self.r['factor_series']),108);self.assertEqual(len(self.r['factor_columns']),6)
  x=np.random.default_rng(2).normal(size=(100,3));self.assertEqual(simultaneous_ci(x,reps=100)['status'],'EXPLORATORY_FAMILYWISE_CI');self.assertEqual(global_gate(['a','b','c'],x)['authority'],0)
 def test_actual_sample(self):self.assertLess(audit()['max_abs_error'],1e-8)
 def test_censored_margin(self):
  d=json.loads((P/'experiments/C6_actual_sample/projection.json').read_text());d['BTCUSDT']['mark'][1][2]*=20;r=replay_margin(d,'2024-01-01','2024-01-05',10,.8,'MONTHLY');self.assertFalse(r['complete']);self.assertIsNone(r['metrics']['cagr'])
 def test_mock_rest_resume(self):
  raw=json.loads((P/'experiments/C6_actual_sample/structured_response.json').read_text());calls=[]
  def get(url):
   calls.append(url);q=urllib.parse.parse_qs(urllib.parse.urlparse(url).query);s=q['symbol'][0];k='f' if '/fundingRate' in url else 'mark' if '/markPriceKlines' in url else 'spot' if '/api/v3' in url else 'perp';return canon(raw[s][k])
  with tempfile.TemporaryDirectory() as tmp:
   m=collect_v10(tmp,'2023-12-31','2024-01-05',list(raw),'carry','rest',get);n=len(calls);self.assertEqual(n,8);m2=collect_v10(tmp,'2023-12-31','2024-01-05',list(raw),'carry','rest',get);self.assertEqual(len(calls),n);self.assertEqual(m['dataset_id'],m2['dataset_id']);d,_=verify_dataset(tmp);self.assertEqual(len(d),2)
 def test_archive(self):
  name='BTCUSDT-1d-2024-01-01.zip';b=io.BytesIO();t=1704067200000
  with zipfile.ZipFile(b,'w') as f:f.writestr(name[:-4]+'.csv',f'{t},1,2,1,2,3,{t+86399999},4,5,6,7,0\n')
  body=b.getvalue();c=(sha(body)+'  '+name).encode();self.assertEqual(read_klines(body,c,name)[0][0],t);self.assertEqual(normalized_timestamp(t*1000),t)
  with self.assertRaises(ValueError):verify_zip(body,b'bad',name)
  with tempfile.TemporaryDirectory() as tmp:
   u='https://data.binance.vision/'+name;calls=[]
   def get(url):calls.append(url);return c if url.endswith('CHECKSUM') else body
   a=mirror(tmp,u,get);self.assertEqual(a,mirror(tmp,u,get));self.assertEqual(len(calls),2)
  self.assertEqual(list(periods('2024-01-01','2024-02-02')),['2024-01','2024-02-01','2024-02-02'])
 def test_queue(self):
  r=Replay(latency_ms=10);r.event(dict(t=0,seq=1,type='book',bids=[[99,2]],asks=[[101,2]]));r.submit('a',1,99,1,0);r.event(dict(t=5,seq=2,type='trade',price=99,qty=5,aggressor=-1));self.assertEqual(len(r.fills),0);r.event(dict(t=10,seq=3,type='book',bids=[[99,2]],asks=[[101,2]]));r.cancel('a',10);r.event(dict(t=15,seq=4,type='trade',price=99,qty=2.5,aggressor=-1));self.assertAlmostEqual(r.q,.5);r.event(dict(t=21,seq=5,type='trade',price=99,qty=10,aggressor=-1));self.assertAlmostEqual(r.q,.5)
  with self.assertRaises(ValueError):r.event(dict(t=22,seq=7,type='trade',price=99,qty=1,aggressor=-1))
  self.assertLess(inventory_quote(100,1,1,1,1,1,.1)[0],inventory_quote(100,0,1,1,1,1,.1)[0])
 def test_alt_pit(self):
  self.assertEqual(put_spread_terminal(0,100,90,2),8);self.assertEqual(put_spread_terminal(200,100,90,2),-2)
  r=dict(event_id='x',available_at=1,event_at=10,revision=1,source_sha256='a'*64);q=dict(r,available_at=5,revision=2);self.assertEqual(event_asof([q,r],3),[r])
 def test_netting(self):
  a=dict(venue='X',account='a',instrument='PERP',qty=1,mark=100,multiplier=1,capacity=100000,reserve=10,account_equity=100,evidence='VERIFIED_RESEARCH');b=dict(a,qty=-1);self.assertEqual(research_gate([a,b],100)['post_net_gross'],0);c=dict(b,instrument='SPOT');self.assertEqual(research_gate([a,c],100)['status'],'BLOCKED');self.assertEqual(research_gate([a,b],100)['authority'],0)
if __name__=='__main__':unittest.main()
