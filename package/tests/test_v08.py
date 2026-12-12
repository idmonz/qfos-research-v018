import sys, pathlib, unittest, gzip,json,copy,numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'code'))
from replay import *
from economic_diagnostics import *
from conditional_primitives import *
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.x=json.load(gzip.open(ROOT/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz'));cls.d=cls.x['data']
 def test_erc_diagonal(self):
  w,rc=erc(np.diag([1.,4.,9.]));np.testing.assert_allclose(w,[6/11,3/11,2/11],atol=1e-6);np.testing.assert_allclose(rc,1/3,atol=1e-6)
 def test_erc_correlated(self):
  S=np.array([[2.,.5,.1],[.5,1.,-.1],[.1,-.1,.4]]);w,rc=erc(S);np.testing.assert_allclose(rc,1/3,atol=1e-6);self.assertAlmostEqual(w.sum(),1)
 def test_erc_singular(self):
  with self.assertRaises(ValueError):erc(np.ones((2,2)))
 def test_cov_inactive(self):
  with self.assertRaises(ValueError):shrink_cov(np.ones((100,2)))
 def test_pit(self):
  r=dict(symbol='A',available_at=20,effective_from=0,effective_to=100,listed_at=0,status='TRADING');self.assertEqual(pit_eligible([r],10,0),[]);self.assertEqual(pit_eligible([r],21,0),['A'])
 def test_pit_absent(self):
  with self.assertRaises(ValueError):pit_eligible([],10,0)
 def test_hmm_prefix(self):
  L=np.array([[.1,.5],[.2,-.2],[3,-5.]]);A=[[.9,.1],[.2,.8]];p=[.5,.5];np.testing.assert_allclose(forward_filter(L,A,p)[:2],forward_filter(L[:2],A,p));np.testing.assert_allclose(forward_filter(L,A,p).sum(1),1)
 def test_cond_calendar(self):
  r=np.arange(100)*.00001;m=np.arange(100)%2==0;v=conditional_mean_calendar(r,m);self.assertEqual(v['n_state'],50);self.assertTrue(v['se']>0)
 def test_block(self):
  a=np.arange(100)/10000;b=a-.001;z=paired_block_ci(a,b);np.testing.assert_allclose(z['ci95_daily'],[.001,.001])
 def test_factor(self):
  rng=np.random.default_rng(42);x=rng.normal(size=(300,2));y=.001+x@np.array([.1,.2]);z=hac_factor(y,x);np.testing.assert_allclose(z['beta'],[.1,.2]);self.assertAlmostEqual(z['alpha_daily'],.001)
 def test_missing_mark(self):
  d=copy.deepcopy(self.d);s=next(iter(d));d[s]['f'][0][2]=None;arrays(d,'2026-12-01',static_start='2026-08-15');
  with self.assertRaises(ValueError):arrays(d,'2026-12-01')
  d[s]['f'][-1][2]=None
  with self.assertRaises(ValueError):arrays(d,'2026-12-01',static_start='2026-08-15')
 def test_duplicate(self):
  d=copy.deepcopy(self.d);s=next(iter(d));d[s]['f'].insert(1,d[s]['f'][0])
  with self.assertRaises(ValueError):arrays(d,'2026-12-01')
 def test_future_signal(self):
  sy,t,k,fc,fr,R=arrays(self.d,'2026-12-01');a,_=signals(t,k,fr,R);k2=k.copy();k2[200:,:,1:]*=1.3;R2=R.copy();R2[200:]*=2;fr2=fr.copy();fr2[200:]*=100;b,_=signals(t,k2,fr2,R2)
  for i in range(75,201):
   for m in a[i]:np.testing.assert_allclose(a[i][m],b[i][m])
 def test_boundary_funding(self):
  sy,t,k,fc,fr,R=arrays(self.d,'2026-12-01');s=sy[0];events=self.d[s]['f'];i=100;self.assertAlmostEqual(fc[i,0],sum(f[1]*f[2] for f in events if t[i-1]<f[0]<=t[i]));self.assertAlmostEqual(fr[i,0],sum(f[1] for f in events if t[i]<=f[0]<t[i]+D))
 def test_actual_fixture_audit(self):
  a=json.load(open(ROOT/'experiments/C4_connector/actual_sample_audit.json'));self.assertEqual(a['rows'],10);self.assertLess(max(a['max_absolute_errors'].values()),1e-8)
if __name__=='__main__':unittest.main(verbosity=2)
