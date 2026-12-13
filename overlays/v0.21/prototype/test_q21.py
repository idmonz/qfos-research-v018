import unittest
import numpy as np
from q21_audit import *

class Tests(unittest.TestCase):
    def test_holm(self):
        np.testing.assert_allclose(holm([.04,.001,.03]),[.06,.003,.06])
    def test_holm_invalid(self):
        with self.assertRaises(ValueError): holm([float('nan')])
    def test_power_resolution(self):
        self.assertEqual(min_bootstrap_draws(64),1279)
        self.assertGreater(64/1000,.05)
    def test_power(self):
        self.assertGreater(power_from_ci(-.1,1.2,m=6)['mde_pp'],power_from_ci(-.1,1.2)['mde_pp'])
    def test_capacity(self):
        np.testing.assert_equal(capacity_share([100,50],[10000,10000]),[.01,.005])
    def test_capacity_invalid(self):
        with self.assertRaises(ValueError): capacity_share([1],[0])
    def test_risk_clock(self):
        w=np.array([[.1],[.1]])
        s=np.array([[[.0001]],[[.01]]])
        self.assertGreater(actual_clock_risk(w,s)[1],.06)
    def make(self, weeks=12):
        start=MONDAY; end=start+weeks*WEEK
        rows=[dict(decision_ms=t,eligible=True,feature_max_av_ms=t-1,label_end_ms=t+DAY,label_av_ms=t+DAY,baseline_loss=1.0+(i%3)*.1,candidate_loss=.8) for i,t in enumerate(range(start,end,DAY))]
        return rows,start,end
    def test_weekly(self):
        r,s,e=self.make(); a=weekly_state_test(r,s,e,DAY)
        self.assertEqual(a['complete_weeks'],12); self.assertEqual(a['status'],'DIAGNOSTIC_ONLY'); self.assertEqual(a,weekly_state_test(r,s,e,DAY)); self.assertGreater(a['mean_gain'],0)
    def test_weekly_short(self):
        r,s,e=self.make(1); self.assertEqual(weekly_state_test(r,s,e,DAY)['status'],'BLOCKED_CALENDAR_SUPPORT')
    def test_missing_row(self):
        r,s,e=self.make();
        with self.assertRaises(ValueError): weekly_state_test(r[:-1],s,e,DAY)
    def test_missing_label_denominator(self):
        r,s,e=self.make(); r[3].update(baseline_loss=None,candidate_loss=None)
        a=weekly_state_test(r,s,e,DAY); self.assertEqual(a['complete_weeks'],11); self.assertLess(a['grid_coverage'],1)
    def test_future_feature(self):
        r,s,e=self.make(); r[3]['feature_max_av_ms']=r[3]['decision_ms']
        with self.assertRaises(ValueError): weekly_state_test(r,s,e,DAY)
    def test_bad_label_clock(self):
        r,s,e=self.make(); r[3]['label_av_ms']=r[3]['decision_ms']
        with self.assertRaises(ValueError): weekly_state_test(r,s,e,DAY)
    def test_bootstrap_resolution(self):
        r,s,e=self.make();
        with self.assertRaises(ValueError): weekly_state_test(r,s,e,DAY,draws=999)

if __name__=='__main__': unittest.main()
