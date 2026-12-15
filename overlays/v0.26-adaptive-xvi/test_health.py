"""Run from this directory: python -B -m unittest -v test_health.py."""
import dataclasses
import unittest

import health as h


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.a = h.Window("X@v1:role", "test", 1, 90, "cost", 30, .01, count=33,
                          effect_lo=.02, effect_hi=.04, gross=5., net=4., cost=1.,
                          risk_pass=True, capital_pass=True, mechanism_intact=True,
                          implementation_ok=True, data_ok=True, blind_released=True,
                          prospective=True, evidence_hash=h.digest(b"A"),
                          reason_proof=h.REOPEN["cost"], proof_hash=h.digest(b"C"))
        self.b = dataclasses.replace(self.a, start=91, stop=180, evidence_hash=h.digest(b"B"))

    def test_defects_and_missing(self):
        for change in (dict(net=None), dict(cost=-1), dict(gross=6.0), dict(count=True),
                       dict(capital_pass=None), dict(effect_hi=float("nan")), dict(data_ok=False),
                       dict(blind_released=False), dict(prospective=False), dict(evidence_hash=None)):
            with self.subTest(change=change):
                self.assertEqual(h.transition("WATCH", dataclasses.replace(self.a, **change)), "DATA_BLOCKED")
        a = dataclasses.replace(self.a, implementation_ok=False, data_ok=False)
        self.assertEqual(h.transition("WATCH", a), "INVALID_IMPLEMENTATION")
        self.assertEqual(h.transition("INVALID_IMPLEMENTATION", self.b, a), "INVALID_IMPLEMENTATION")

    def test_recovery_is_not_rolling_performance(self):
        self.assertEqual(h.transition("WATCH", self.a), "WATCH")
        self.assertEqual(h.transition("DORMANT", self.a), "RECOVERY_WATCH")
        self.assertEqual(h.transition("RECOVERY_WATCH", self.b, self.a), "HEALTHY")
        for ch in (dict(count=29), dict(risk_pass=False), dict(capital_pass=False),
                   dict(mechanism_intact=False), dict(reason_proof=h.REOPEN["role"]),
                   dict(proof_hash=None), dict(effect_lo=0)):
            self.assertEqual(h.transition("DORMANT", dataclasses.replace(self.a, **ch)), "DORMANT")

    def test_decay_requires_corroboration(self):
        weak = dict(effect_hi=-.01, effect_lo=-.05)
        self.assertEqual(h.transition("HEALTHY", dataclasses.replace(self.a, **weak)), "WATCH")
        weak["mechanism_intact"] = False
        a, b = (dataclasses.replace(w, **weak) for w in (self.a, self.b))
        self.assertEqual(h.transition("HEALTHY", a), "DECAYING")
        self.assertEqual(h.transition("DECAYING", b, a), "DORMANT")

    def test_block_reuse_and_contract_drift(self):
        for ch in (dict(start=90), dict(cohort="other"), dict(uid="changed"),
                   dict(cause="data"), dict(threshold=-.1), dict(min_episodes=10),
                   dict(evidence_hash=self.a.evidence_hash)):
            with self.assertRaises(ValueError):
                h.transition("RECOVERY_WATCH", dataclasses.replace(self.b, **ch), self.a)

    def test_prefix_and_chain(self):
        x = {k: [(i % (j+5))-1 for i in range(514)] for j, k in enumerate(h.COLS)}
        dates = list(range(514))
        reg = h.registry([dict(model="Q26_ALWAYS", period="Q26", role="reference")], x)
        old = list(h.history(x, dates, reg))
        _, w = h.split_paths(x, "EQ2")
        for col in x.values():
            col[350:] = [-3*v+17 for v in col[350:]]
        new = list(h.history(x, dates, reg))
        self.assertEqual([a for a in old if a["label"] < 352], [a for a in new if a["label"] < 352])
        _, w2 = h.split_paths(x, "EQ2")
        self.assertEqual(w[:352-181], w2[:352-181])
        head = h.TAPE
        for e in old:
            self.assertEqual(e["prev"], head)
            self.assertEqual(e["authority"], 0)
            self.assertEqual(e["label"]-e["through"], 2)
            head = e.pop("hash")
            self.assertEqual(head, h.digest(h.wire(e)))

    def test_no_market_permission_from_signals(self):
        x = {k: [1.0]*514 for k in h.COLS}
        r = h.registry([dict(model="Q26_ALWAYS", period="Q26", role="reference")], x)
        self.assertTrue(all(a["authority"] == 0 and a["current"] in
                            {"DATA_BLOCKED", "INVALID_IMPLEMENTATION"} for a in r["rows"]))
        self.assertEqual(r["prospective_days"], 0)
        self.assertEqual({a["source_column"] for a in r["rows"] if a["model"] == "AF04"},
                         {"GOLD_TREND"})


if __name__ == "__main__":
    unittest.main()
