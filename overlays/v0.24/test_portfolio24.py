"""Offline regression and negative checks on frozen Q24 evidence."""

import unittest

from future24 import plan
from portfolio24 import REG, D, I, drought, e, np, read, sha
from stats24 import endpoints, sufficient
from verify24 import chain, results, rows


class Portfolio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with np.load(I / "portfolio.npz") as book:
            cls.tape = {k: book[k] for k in book.files}
        cls.stat = read(D / "Q24_STATISTICAL_REVIEW.json")

    def test_gates(self):
        results()

    def test_tamper(self):
        lines = (D / "Q24_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
        lines[0] = lines[0].replace(b'"authority": 0', b'"authority": 1')
        with self.assertRaises(ValueError):
            chain(lines, REG)

    def test_legacy_parity(self):
        with np.load(D.parent / "v0.23/internal/books.npz") as prior:
            for model in ["EQ1", "EQ2"]:
                name = model + "_ledger"
                np.testing.assert_array_equal(self.tape[name], prior[name])

    def test_no_lookahead(self):
        data, _, o, _, s, t, _ = e.dataset()
        bars = np.array([v["perp"] for v in data.values()], float).transpose(1, 0, 2)
        idx = np.arange(t - 16, len(o) - 2)
        cut = idx[417]
        bars[cut:, :, 4:6] *= 1.5
        z, _ = drought(bars, idx, s[idx])
        np.testing.assert_allclose(
            z[15:418], self.tape["D_target"][:403], rtol=0, atol=1e-12
        )

    def test_equal_exposure(self):
        for n in ["EQ1", "EQ2"]:
            u = self.tape[n + "_ledger"]
            v = self.tape[n + "_J_ledger"]
            np.testing.assert_allclose(
                u[:, [6, 7, 21]], v[:, [6, 7, 21]], rtol=0, atol=1e-10
            )

    def test_fee_and_funding(self):
        for n in self.tape:
            if not n.endswith("_ledger"):
                continue
            x = self.tape[n]
            np.testing.assert_allclose(
                x[:, 0],
                10000 + np.cumsum(x[:, 2] + x[:, 3] - x[:, 4] - x[:, 5]),
                atol=1e-7,
                rtol=0,
            )
            np.testing.assert_allclose(
                x[:, 1], self.tape[n[:-7] + "_asset"].sum(1), rtol=0, atol=1e-10
            )

    def test_policy_endpoints(self):
        for name, d in self.stat.items():

            def summary(k):
                return sufficient(self.tape[k + "_asset"], self.tape[k + "_ledger"])

            m = summary(name)
            b = summary(d["base"]) if d["base"] != "CASH" else np.zeros_like(m)
            point, ret = endpoints(np.column_stack((m, b)).mean(0), d["kind"])
            self.assertAlmostEqual(point, d["point"], places=10)
            self.assertAlmostEqual(ret, d["annual_pp"], places=10)

    def test_financial_floor(self):
        for k in ["EQ1_BAND", "EQ2_BAND"]:
            x = self.stat[k]
            self.assertLess(x["holm"], 0.05)
            self.assertLess(x["point"], 0.1)
            self.assertEqual(x["failed_gates"], ["effect"])

    def test_all_scenarios(self):
        for x in rows("Q24_COST_AND_CAPITAL_EFFICIENCY.csv"):
            self.assertGreater(float(x["final"]), 0)
            self.assertGreaterEqual(float(x["min_free_1x"]), -1e-7)
            self.assertAlmostEqual(float(x["opex"]), 35 * float(x["monthly"]), places=7)

    def test_inputs(self):
        for n, h in read(D / "Q24_VERIFICATION.json")["local"].items():
            self.assertEqual(sha(I / n), h)

    def test_alternative_nulls(self):
        self.assertEqual(
            list(read(D / "Q24_ALTERNATIVES.json")["new_economics"].values()),
            [None] * 5,
        )

    def test_future_empty(self):
        self.assertEqual(plan(), read(D / "FUTURE_OBSERVATION_CONTRACT.json"))
        self.assertEqual(plan()["observations"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
