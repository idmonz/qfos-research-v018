import unittest, csv
from experiment import capture, design, strategies, read, D, I, Q, sha, reg, np, risk


class Historical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx, raw = capture()
        cls.books, cls.groups, cls.S = design(cls.ctx, raw)

    def test_future_close(self):
        data, _, o, _, _, t, _ = self.ctx
        bars = np.array([v["perp"] for v in data.values()], float).transpose(1, 0, 2)
        idx = np.arange(t - 16, len(o) - 2)
        p = bars[:, :, 4].copy()

        def run():
            return strategies(p, idx, self.S, bars[:, 0, 0])

        start = run()
        j = idx[500]
        p[j:] *= np.linspace(0.8, 1.4, 8)
        other = run()
        for left, right in zip(start, other):
            np.testing.assert_array_equal(left[:501], right[:501])

    def test_projection(self):
        ctx = self.ctx
        t = ctx[4]
        for name in ("A", "L"):
            for pos, w in enumerate(self.books[name]):
                if (int(ctx[-1][0]) // 86400000 + pos - 16 + 3) % 7 == 0:
                    self.assertLess(abs(w @ self.S[pos].sum(1)), 1e-10)
                    self.assertLess(abs(w.sum()), 1e-10)

    def test_target_limits(self):
        for v in self.books.values():
            self.assertTrue(abs(v).sum(1).max() <= 1 + 1e-10)
            self.assertTrue(risk(v, self.S).max() <= 0.060000001)

    def test_portfolio_cashflow(self):
        with np.load(I / "books.npz") as b:
            for k in self.books:
                a = b[k + "_ledger"]
                np.testing.assert_allclose(
                    np.diff(np.r_[10000, a[:, 0]]),
                    a[:, 2] + a[:, 3] - a[:, 4] - a[:, 5] - a[:, 17] - a[:, 18],
                    rtol=0,
                    atol=1e-8,
                )
                self.assertGreaterEqual(a[:, 22].min(), -1e-7)

    def test_same_fund(self):
        for k in ["EQ1", "EQ2"]:
            for n in "AL":
                np.testing.assert_allclose(
                    self.books[k + "_ADD_" + n],
                    0.875 * self.books[k] + 0.125 * self.books[n],
                )

    def test_no_duplicate_saving(self):
        for k, v in read(D / "Q23_ATTRIBUTION.json").items():
            self.assertLessEqual(v["actual_fee"], v["virtual_unnetted_fee"] + 1e-8)
            self.assertAlmostEqual(
                sum(x["risk_share"] for x in v["by_asset"].values()), 1
            )

    def test_operating_cost_once(self):
        with (D / "Q23_COST_AND_CAPITAL_EFFICIENCY.csv").open() as f:
            a = list(csv.DictReader(f))
        self.assertEqual(len(a), 312)
        for x in a:
            self.assertEqual(float(x["opex"]), 35 * float(x["monthly"]))

    def test_raw_unchanged(self):
        for k, h in reg["Q22"].items():
            self.assertEqual(sha(Q / k), h)
        for k, h in read(D / "Q23_VERIFICATION.json")["private_files"].items():
            self.assertEqual(sha(I / k), h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
