import sys,pathlib,tempfile,unittest,json,math
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'code'))
from lake_v12 import import_lake,verify_lake,check_array
from dataset_v11 import compact,fnv
from collect import sha
from governance_v12 import dsr,cscv,spa
from relative_v12 import maintenance_margin,policy_asof,pca_residual_target,calendar_basis,pair_replay
from conditional_v12 import sleeve_allocation,simple_probability
from microstructure_v12 import Depth,check_order
from alternative_v12 import matched_vrp,executable_straddle
from replay import D,ms
class V12(unittest.TestCase):
 def test_lake_actual_short(self):
  a=json.loads((P/'experiments/C6_actual_sample/structured_response.json').read_text());c=dict(start='2023-12-31',end='2024-01-05',evaluation_start='2024-01-01',assets=[]);s=dict(symbols=list(a),source_dataset_id='actual_short_fixture',arrays=[])
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp);i=p/'in';i.mkdir();o=p/'out'
   for sym,v in a.items():
    k,f=v['perp'],v['f'];r=dict(symbol=sym,klines=k,funding=f);(i/(sym+'.json')).write_bytes(compact(r));c['assets'].append(dict(symbol=sym,page_id='fixture',bars=len(k),funding=len(f),sha256=[sha(compact(k)),sha(compact(f))],fnv=[fnv(k),fnv(f)]))
    for kind,rows in [('klines',k),('funding',f)]:s['arrays'].append(dict(symbol=sym,kind=kind,rows=len(rows),sha256=sha(compact(rows)),page='fixture',start=c['start'],end=c['end']))
   sp=p/'spec.json';sp.write_text(json.dumps(s));pm=p/'perp.json';pm.write_text(json.dumps(c));m=import_lake(i,o,sp,pm);self.assertEqual(m,verify_lake(o,sp)[1]);self.assertEqual(m,import_lake(i,o,sp,pm));next((o/'raw').iterdir()).write_bytes(b'bad')
   with self.assertRaises(ValueError):verify_lake(o,sp)
 def test_digest(self):
  a=json.loads((P/'specs/C8_vault_spec.json').read_text());self.assertEqual(sum(x['rows'] for x in a['arrays']),44248);self.assertEqual(len(a['arrays']),20)
  with self.assertRaises(ValueError):check_array([],a['arrays'][0])
 def test_governance(self):
  x=np.random.default_rng(41).normal(.0001,.01,(160,5));x[:,0]+=.002;d=dsr(x);self.assertTrue(d['scenarios'][0]['dsr']>=d['scenarios'][-1]['dsr']);self.assertEqual(cscv(x,8)['splits'],70);a=spa(x,1,reps=150);self.assertEqual(a,spa(x,1,reps=150));self.assertLessEqual(a['pvalues']['lower'],a['pvalues']['upper']);self.assertEqual(a['authority'],0)
 def test_governance_fail(self):
  with self.assertRaises(ValueError):dsr(np.ones((100,3)))
 def test_margin(self):
  b=[dict(notionalFloor=0,notionalCap=100,maintMarginRatio=.01,cum=0),dict(notionalFloor=100,notionalCap=200,maintMarginRatio=.02,cum=1)];self.assertAlmostEqual(maintenance_margin(150,b),2);r=dict(symbol='BTC',source_sha256='a'*64,account_mode='LINEAR_USDM_ISOLATED_SINGLE_POSITION',notional_coef_applied=True,effective_from=1,effective_to=10,available_at=3,brackets=b);self.assertEqual(policy_asof([r],'BTC',5),r)
  for t in (2,10):
   with self.assertRaises(ValueError):policy_asof([r],'BTC',t)
 def test_pair(self):
  r=np.random.default_rng(51);n=220;ts=ms('2023-07-01');x=np.exp(np.cumsum(r.normal(0,.02,n)))*100;y=x**.8*np.exp(r.normal(0,.03,n));d={s:dict(perp=[[ts+i*D,v,v,v,v,1,0] for i,v in enumerate(c)],f=[]) for s,c in [('BTCUSDT',x),('ETHUSDT',y)]};a=pair_replay(d);self.assertTrue(np.isfinite(a['rows']).all());self.assertLessEqual(np.max(np.abs(a['targets']).sum(1)),1+1e-12)
 def test_pca(self):
  x=np.random.default_rng(5).normal(size=(200,8));a=pca_residual_target(x,150);x[150:]+=100;np.testing.assert_array_equal(a,pca_residual_target(x,150));self.assertAlmostEqual(a.sum(),0);self.assertLessEqual(abs(a).sum(),1+1e-12);self.assertAlmostEqual(calendar_basis(100,101,30*D,60*D,0),math.log(1.01)*365/30)
 def test_conditional(self):
  x=np.random.default_rng(10).normal(0,.01,(300,5));p=simple_probability(x[:,0]);a=sleeve_allocation(x,p,extra_fee_bp=0);b=sleeve_allocation(x,p,extra_fee_bp=20);self.assertTrue(np.all(b['returns']<=a['returns']+1e-15));x[250:]+=0.1;c=sleeve_allocation(x,simple_probability(x[:,0]),extra_fee_bp=0);np.testing.assert_array_equal(a['weights'][:251],c['weights'][:251]);np.testing.assert_allclose(a['weights'].sum(1),1)
 def test_depth_gap(self):
  b=Depth('BTC',dict(lastUpdateId=10,E=1,bids=[['100','1']],asks=[['101','1']]));e=dict(s='BTC',U=9,u=11,pu=8,E=2,b=[['100','2']],a=[]);self.assertTrue(b.apply(e,1));self.assertEqual(b.replay_book(2,1)['bids'],[['100','2']]);e.update(U=13,u=14,pu=12,E=3)
  with self.assertRaises(ValueError):b.apply(e,2)
  with self.assertRaises(ValueError):b.replay_book(3,2)
 def test_order_filter(self):
  f=[dict(filterType='PRICE_FILTER',tickSize='.1',minPrice='1',maxPrice='1000'),dict(filterType='LOT_SIZE',stepSize='.001',minQty='.001',maxQty='10'),dict(filterType='MIN_NOTIONAL',notional='5')];self.assertTrue(check_order('100.1','.1',f))
  with self.assertRaises(ValueError):check_order('100.12','.1',f)
 def test_vrp(self):
  a=matched_vrp(.5,[0,D,2*D],[100,101,100],0,2*D,0,'a'*64);self.assertAlmostEqual(a['implied_variance'],.25)
  with self.assertRaises(ValueError):matched_vrp(.5,[0,2*D],[100,100],0,2*D,0,'a'*64)
 def test_straddle(self):
  q=dict(source_sha256='a'*64,exchange_at=1,available_at=2,expiry=10000,strike=100,underlying='BTC',currency='USD',unit=1,bid=1,ask=2,bid_size=2,ask_size=1);c=q|{'side':'CALL'};p=q|{'side':'PUT'};self.assertEqual(executable_straddle(c,p,1,2)['premium'],4)
  with self.assertRaises(ValueError):executable_straddle(c,p,-1,1)
if __name__=='__main__':unittest.main()
