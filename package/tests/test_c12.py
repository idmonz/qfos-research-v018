import unittest, numpy as np
from c12_portfolio import cap,risk,match,replay,hac,holm,targets
from c12b_execution import band_replay

class TestC12(unittest.TestCase):
    def test_caps_match(self):
        c=np.repeat(np.eye(4)[None,:,:]*.0004,3,axis=0)
        a=np.tile([.5,.5,-.5,-.5],(3,1));b=a*.1
        x=cap(a,c); self.assertLessEqual(abs(x).sum(1).max(),1+1e-12)
        self.assertLessEqual(risk(x,c).max(),.06+1e-12)
        for mode in ['risk','gross']:
            l,r=match(x,cap(b,c),c,mode)
            np.testing.assert_allclose(risk(l,c) if mode=='risk' else abs(l).sum(1),risk(r,c) if mode=='risk' else abs(r).sum(1))
    def test_fee_terminal(self):
        o=np.ones((4,2))*100;f=np.zeros((3,2));c=np.zeros((4,2,2));w=np.tile([.1,-.1],(4,1))
        r=replay(w[None,:,:],o,f,c,1,10,0)[0]
        self.assertGreater(r[-1,5],0);self.assertLess(r[-1,0],10000)
        nav=np.r_[10000,r[:,0]]
        np.testing.assert_allclose(np.diff(nav),r[:,2]+r[:,3]-r[:,4]-r[:,5],atol=1e-9)
    def test_zero_band_parity(self):
        o=np.array([[100,100],[100,100],[101,99],[102,98],[98,102]],float)
        f=np.zeros((4,2));c=np.zeros((5,2,2));w=np.tile([.1,-.1],(5,1))
        r=replay(w[None,:,:],o,f,c,1,10,0)[0]
        b,_=band_replay(w,o,f,c,1,10,0,0)
        np.testing.assert_allclose(r,b,atol=1e-9)
    def test_band_exact_hold(self):
        o=np.ones((5,2))*100;f=np.zeros((4,2));c=np.zeros((5,2,2))
        w=np.array([[0,0],[.10,-.10],[.101,-.101],[.102,-.102],[0,0]])
        r,b=band_replay(w,o,f,c,1,0,0)
        self.assertEqual(b['exact_hold_asset_days'],4)
        self.assertGreater(r[-1,8],0) # terminal trade despite no fee
    def test_band_zero_target_closes(self):
        o=np.ones((5,2))*100;f=np.zeros((4,2));c=np.zeros((5,2,2))
        w=np.array([[0,0],[.002,-.002],[0,0],[0,0],[0,0]])
        r,b=band_replay(w,o,f,c,1,10,0)
        self.assertEqual(r[1,6],0);self.assertGreater(r[1,4],0)
    def test_holm(self):
        np.testing.assert_allclose(holm([.01,.04,.02]),[.03,.04,.04])
    def test_target_invalid(self):
        d={str(i):{'perp':[[j*86400000,100,101,99,100+j/10,0,0] for j in range(70)]} for i in range(4)}
        with self.assertRaises(ValueError):targets(d,np.zeros((70,4,4)))
if __name__=='__main__':unittest.main()
