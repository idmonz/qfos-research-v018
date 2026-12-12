import unittest, numpy as np
from c10_attribution import coalitions, replay, shapley, hac, holm
class C10(unittest.TestCase):
    def test_additive_shapley(self):
        x=np.arange(1.,6.);v=np.array([sum(x[i] for i in range(5) if m&(1<<i)) for m in range(32)])
        np.testing.assert_allclose(shapley(v),x)
    def test_interaction_shapley(self):
        v=np.array([float((m&3)==3) for m in range(32)])
        np.testing.assert_allclose(shapley(v),[.5,.5,0,0,0],atol=1e-14)
    def test_cap(self):
        a=np.ones((5,4,3));cov=np.repeat(np.eye(3)[None,:,:]*.01,4,axis=0)
        w=coalitions(a,cov)
        self.assertLessEqual(abs(w).sum(2).max(),1+1e-12)
        self.assertLessEqual(np.sqrt(np.einsum('mti,tij,mtj->mt',w,cov,w)*365).max(),.06+1e-12)
        np.testing.assert_equal(w[0],0)
    def test_replay_terminal(self):
        O=np.full((5,2),100.);fc=np.zeros((4,2));w=np.zeros((2,5,2));w[1,:,0]=.5
        r=replay(w,O,fc,1,10,0)
        self.assertEqual(r[0,-1,4],10000)
        self.assertLess(r[1,-1,4],10000)
        self.assertAlmostEqual(r[1,-1,4],10000*(1-.0005*.5)/(1+.0005*.5),places=3)
        np.testing.assert_allclose(r[:,:,0],r[:,:,1:4].sum(2),atol=1e-12)
    def test_holm(self):
        np.testing.assert_allclose(holm([.04,.01,.03]),[.06,.03,.06])
    def test_hac_zero(self):
        self.assertEqual(hac(np.zeros(100)),[0.,0.,0.,1.])
if __name__=='__main__':unittest.main()
