import sys,pathlib,unittest,json,gzip
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'code'))
from portfolio_v13 import match_targets,replay_sleeves,boundary_funding,family_sleeves,causal_budgets
from independent_v11 import interval_replay
from c7_replay_v11 import signals
from forward_v13 import seal,verify_seal,pit_membership
from relative_v12 import pca_residual_target
from replay import ms,D
class C9(unittest.TestCase):
 def test_equal_opposite(self):
  O=np.array([[100],[100],[110],[90]],float);fc=np.zeros((3,1));s=np.tile(np.array([[[.3],[-.3]]]),(4,1,1));net=replay_sleeves(O,fc,s,1);seg=replay_sleeves(O,fc,s,1,mode='seg');self.assertTrue(np.all(net[:,0]==10000));self.assertLess(seg[-1,0],10000);self.assertEqual(net[:,4:6].sum(),0)
 def test_same_direction_no_saving(self):
  o=np.array([[100],[100],[110],[90]],float);f=np.zeros((3,1));s=np.tile(np.array([[[.2],[.3]]]),(4,1,1));a=replay_sleeves(o,f,s,1);b=replay_sleeves(o,f,s,1,mode='seg');np.testing.assert_allclose(a,b,rtol=1e-12,atol=1e-10)
 def test_zero_cost_same_nav(self):
  rng=np.random.default_rng(3);o=np.exp(np.cumsum(rng.normal(0,.03,(40,3)),axis=0))*100;f=rng.normal(0,.01,(39,3));s=rng.uniform(-.1,.1,(40,3,3));a=replay_sleeves(o,f,s,2,0);b=replay_sleeves(o,f,s,2,0,mode='seg');np.testing.assert_allclose(a[:,:6],b[:,:6]);self.assertGreaterEqual(b[:,6].sum(),a[:,6].sum())
 def test_c7_fam_parity(self):
  d=self.fixture();ctx=signals(d,'2026-08-15');W,O,f,c,st,*_=ctx;s=family_sleeves(ctx);np.testing.assert_allclose(s.sum(1),W['FAM_EW'],atol=1e-13)
  for bp,lag in ((10,0),(40,0),(10,1)):
   a=replay_sleeves(O,f,s,st,bp,lag);b=interval_replay(O,f,W['FAM_EW'],st,bp,lag,c);np.testing.assert_allclose(a[:,:6],b[:,:6],atol=1e-8,rtol=1e-10)
 @staticmethod
 def fixture():
  d=json.loads(gzip.decompress((P/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz').read_bytes()))['data'];return {s:dict(perp=[r+[r[5]*.5] for r in x['k']],f=x['f']) for s,x in d.items()}
 def test_match(self):
  a=np.array([[.2,.3],[0,0]]);b=np.array([[.1,-.2],[.4,.5]]);c=np.tile(np.eye(2),(2,1,1));x,y=match_targets(a,b,c,'risk');np.testing.assert_allclose(np.linalg.norm(x,axis=1),np.linalg.norm(y,axis=1));x,y=match_targets(a,b,c,'gross');np.testing.assert_allclose(abs(x).sum(1),abs(y).sum(1));self.assertTrue(np.all(y[1]==0))
 def test_boundary(self):
  t=ms('2024-01-01');ts=np.arange(4)*D+t;d={'A':{'f':[[t+D+7,.01,100],[t+2*D,.02,100]]}};a,n=boundary_funding(d,ts,1,0);b,k=boundary_funding(d,ts,1);np.testing.assert_allclose(a[:,0],[0,3,0]);np.testing.assert_allclose(b[:,0],[1,2,0]);self.assertEqual((n,k),(0,1))
 def test_prefix_pca(self):
  r=np.random.default_rng(42).normal(size=(200,8));a=pca_residual_target(r,150);r[150:]+=10;b=pca_residual_target(r,150);np.testing.assert_allclose(a,b);self.assertAlmostEqual(a.sum(),0,places=10)
 def test_causal_budget_prefix(self):
  d=self.fixture();ctx=signals(d,'2026-08-15');W,O,f,c,st,*_=ctx;a=causal_budgets(ctx,window=30,min_mass=2);O2=O.copy();cut=len(O)-3;O2[cut:]*=1.1;b=causal_budgets((W,O2,f,c,*ctx[4:]),window=30,min_mass=2);np.testing.assert_allclose(a[:cut],b[:cut]);np.testing.assert_allclose(a.sum(1),1)
 def test_forward_seal(self):
  p=dict(research_cutoff='2026-12-12',forward_start='2026-12-13',forward_end='2027-06-11',models=['T30'],cost_lag=[[10,0]],dataset_id='a'*64,code_hashes={'x':'b'*64},pit_required=True,selection_rule='NO_POST_START_RETUNING');r=seal(p);self.assertEqual(verify_seal(r),p);r['protocol']=p|{'models':['EQ1']};self.assertRaises(ValueError,verify_seal,r)
 def test_pit_fail_closed(self):
  r=dict(symbol='A',effective_from=0,effective_to=100,available_at=5,listed_at=1,status='TRADING',source_sha256='a'*64);self.assertRaises(ValueError,pit_membership,[r],['A','B'],10);self.assertRaises(ValueError,pit_membership,[r],['A'],4);self.assertEqual(pit_membership([r],['A'],10,10),[]);self.assertEqual(pit_membership([r],['A'],10),['A']);self.assertRaises(ValueError,pit_membership,[r,r],['A'],10)
 def test_replay_bad_inputs(self):
  o=np.ones((4,1));f=np.zeros((3,1));s=np.full((4,2,1),.6);self.assertRaises(ValueError,replay_sleeves,o,f,s,1)
 def test_stage_resume(self):
  import tempfile
  from stage_v13 import stage,finalize
  from dataset_v11 import compact
  from collect import sha
  t=ms('2024-01-01');r=[t,'100','101','99','100','1',t+D-1,'100',1,'0.5','50','0'];x={'symbol':'A','klines':[r]};y={'symbol':'A','spot':[r]}
  with tempfile.TemporaryDirectory() as tmp:
   p=pathlib.Path(tmp);e=p/'exports';e.mkdir();spec=p/'spec.json';spec.write_text(json.dumps({'symbols':['A'],'arrays':[dict(symbol='A',kind=k,rows=1,sha256=sha(compact([r])),page='fixture',start='2024-01-01',end='2024-01-01') for k in ('klines','spot')]}));(e/'a.json').write_bytes(compact(x));m,bad=stage(e,p/'stage',spec);self.assertEqual(m['missing'],['A/spot']);self.assertFalse(bad);self.assertRaises(ValueError,finalize,p/'stage',p/'lake',spec);(e/'a.json').unlink();(e/'b.json').write_bytes(compact(y));m,bad=stage(e,p/'stage',spec);self.assertEqual(m['rows'],2);self.assertEqual(m['status'],'READY_FOR_FULL_IMPORT');q=next((p/'stage'/'objects').glob('*.raw'));q.write_text('tamper');self.assertRaises(ValueError,stage,e,p/'stage',spec)
if __name__=='__main__':unittest.main()
