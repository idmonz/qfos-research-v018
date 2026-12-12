import sys,pathlib,unittest,gzip,json,copy
import numpy as np
P=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'code'))
from replay import static_replay,arrays,ms
from economic_replay import target_panel,replay_economic,PAIRS
class C5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=json.loads(gzip.decompress((P/'legacy_v07/experiments/SYNTHETIC_test_fixture.json.gz').read_bytes()))['data'];cls.d=d;cls.start='2026-08-15';cls.end='2026-12-01';cls.buy=np.array([[r[5]*(.5+.15*np.sin(i*.19+j*.7)) for j,(s,r) in enumerate([(s,d[s]['k'][i]) for s in d])] for i in range(len(next(iter(d.values()))['k']))]);cls.r=replay_economic(d,cls.buy,cls.start,cls.end)
    def test_c4_preserved(self):
        b=static_replay(self.d,10,0,self.start,self.end)
        for id in b['metrics']:
            for key in ('total','cagr','mdd','vol','sharpe','turnover','price','funding','fee'):
                self.assertAlmostEqual(b['metrics'][id][key],self.r['metrics'][id][key],places=9)
    def test_models(self):self.assertEqual(len(self.r['metrics']),42)
    def test_risk_match(self):
        for a,b in PAIRS:
            if a.startswith(('TOPG','FAM')):continue
            for x,y in zip(self.r['ledger'][a],self.r['ledger'][b]):self.assertAlmostEqual(x['forecast_vol'],y['forecast_vol'],places=12)
    def test_gross_match(self):
        for x,y in zip(self.r['ledger']['TOPG_1'],self.r['ledger']['TOPG_2']):self.assertAlmostEqual(x['gross'],y['gross'],places=12)
    def test_accounting(self):
        for id,rows in self.r['ledger'].items():
            old=10000
            for r in rows:
                self.assertAlmostEqual(r['nav'],old+r['price']+r['fund']-r['fee'],places=8);self.assertLessEqual(r['gross'],1+1e-10);old=r['nav']
            self.assertEqual(sum(abs(x) for x in rows[-1]['q']),0)
    def test_erc(self):
        for a in self.r['allocation']:
            self.assertLessEqual(a['rc_error'],1e-6);self.assertAlmostEqual(sum(a['erc']),1,places=10)
    def test_flow_validation(self):
        sy,ts,k,fc,fr,R=arrays(self.d,self.end,static_start=self.start);bad=self.buy.copy();bad[0,0]=-1
        with self.assertRaises(ValueError):target_panel(ts,k,fr,R,bad)
    def test_prefix_mutation(self):
        sy,ts,k,fc,fr,R=arrays(self.d,self.end,static_start=self.start);a,_,_=target_panel(ts,k,fr,R,self.buy);kk=k.copy();rr=R.copy();bb=self.buy.copy();ff=fr.copy();kk[200:,:,1:5]*=1.25;rr[200:]*=2;bb[200:]*=.8;ff[200:]*=2;b,_,_=target_panel(ts,kk,ff,rr,bb)
        for t in range(75,201):
            for id in a[t]:np.testing.assert_allclose(a[t][id],b[t][id],atol=1e-13)
    def test_diagnostics(self):self.assertEqual(len(self.r['factor_diagnostics']),14);self.assertEqual(len(self.r['paired_bootstrap']),11)
    def test_lag(self):
        r=replay_economic(self.d,self.buy,self.start,self.end,10,1,True)
        for row in r['ledger']['EQ6'][:-1]:self.assertEqual(row['t']-row['decision_source'],86400000)
if __name__=='__main__':unittest.main()
