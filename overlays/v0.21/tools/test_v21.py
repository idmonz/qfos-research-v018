from prospective import *
from calendar21 import masks,features
import unittest
class Checks(unittest.TestCase):
 def test_power(self):
  self.assertIsNone(power()['achieved'])
  n=power()['required'];self.assertGreaterEqual(power(bets=n)['achieved'],.8);self.assertLess(power(bets=n-1)['achieved'],.8)
 def test_fold(self):
  t=np.arange(345600-28*86400,345600+604800);m=np.ones(t.shape,bool)
  a,b=fold(t,t-1,t+1,345600,m);self.assertLess(t[a][-1]+1,t[b][0]-1)
  with self.assertRaises(ValueError):fold(t,t,t+1,345600,m)
 def test_calendar(self):
  t=np.arange(345600,345600+604800);b=np.ones(len(t));v=np.ones((len(t),4))*.95;m=np.ones(len(t),bool)
  self.assertTrue(np.allclose(week(t,b,v,m),.05))
  m[:18000]=False
  with self.assertRaises(ValueError):week(t,b,v,m)
  with self.assertRaises(ValueError):week(t[2:],b[2:],v[2:],m[2:])
 def test_dependence(self):
  mon=345600+604800*np.arange(16);gain=np.random.default_rng(7).normal(size=(16,4))
  for z in diagnostic(mon,gain).values():
   self.assertGreaterEqual(min(z['raw']),1/20000);self.assertTrue(np.all(np.array(z['holm'])>=z['raw']))
  mon[9:]+=604800
  with self.assertRaises(ValueError):diagnostic(mon,gain)
 def test_missing_and_future(self):
  t=np.arange(1,102);g=np.zeros((101,24),int);g[:,2]=1;g[:,0]=g[:,17]=t*1000-1;f=np.zeros(101,int);c=np.zeros(101,int)
  f[81]=1;_,d,b=masks(g,c,f,t);self.assertTrue(d[80] and not b[80]);self.assertFalse(d[81:].any())
  g[52,0]=t[52]*1000
  with self.assertRaises(ValueError):masks(g,c,f,t)
 def test_repr(self):
  g=np.ones((90,24),int);x,y=features(g);g[61:]*=100;u,v=features(g)
  for a,b in zip([x,*y],[u,*v]):np.testing.assert_array_equal(a[:61],b[:61])
 def test_placebo(self):
  t=np.arange(86400*3);x=t[:,None].astype(float);tr=t<172800
  s,l,m=placebos(x,t,tr,t>=0)
  np.testing.assert_array_equal(s[~tr],x[~tr]);self.assertTrue(np.all((s[tr,0]//86400)==(t[tr]//86400)))
  self.assertTrue(np.all(l[m,0]==t[m]-86400))
 def test_train_only(self):
  x=np.arange(100.)[:,None];y=x[:,0].copy();tr=y<80
  base=fit(x,y,tr,~tr);y[~tr]=1e10;np.testing.assert_array_equal(fit(x,y,tr,~tr),base)
 def test_drift(self):
  x,w,fee,k=anchor(np.array([1.,2.]),np.array([100.,80.]),1000.,np.array([.12,.12]),np.eye(2)*.0001,.0005,np.ones(2))
  np.testing.assert_allclose(x,[.10,.16]);self.assertAlmostEqual(fee,.0005*np.abs((1-fee)*w-x).sum())
  self.assertLess(max(k[:-1]),1e-6)
 def test_holm(self):
  np.testing.assert_allclose(holm(np.array([.03,.01,.04,.12])),[.09,.04,.09,.12])
if __name__=='__main__':unittest.main(verbosity=2)
