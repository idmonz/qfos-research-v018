import sys
import unittest

from breadth import pair, rank
from matrix import D, I, Q, V, W, load, np, read, sha, sr
from stack import batch, expand, keys, weights
from validate import bootstrap
from verify_stack import results, verify_chain


class Stack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = load("ALPHA_RETURN_MATRIX.npz")
        cls.a = load("stack.npz")

    def test_integrity(self):
        results()
        for parent in [V, Q]:
            for n, h in read(parent / "SHA256.json").items():
                self.assertEqual(sha((W if parent == V else parent) / n), h)

    def test_tamper(self):
        v = (D / "Q24S_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
        v[3] += b" "
        with self.assertRaises(ValueError):
            verify_chain(v)

    def test_private_hash(self):
        for n, h in read(D / "INDEPENDENT_ACCOUNTING.json")["tapes"].items():
            self.assertEqual(sha(I / n), h)

    def test_no_imputation(self):
        x = self.m["net"][:280].copy()
        x[0, 0] = np.nan
        with self.assertRaises(ValueError):
            weights(x)
        self.assertTrue(
            ((~self.m["active"]) & (self.m["standalone"][:, :, 4] > 0)).any()
        )
        self.assertIsNone(pair(np.zeros(90), np.arange(90)))

    def test_duplicates(self):
        self.assertAlmostEqual(rank(np.ones((4, 4))), 1)
        self.assertAlmostEqual(rank(np.eye(4)), 4)
        a = self.a["base"][:, :7, 1]
        self.assertLess(abs(a - a[:, [0]]).max(), 1e-14)

    def test_fold_design(self):
        x = self.m["net"].copy()
        for f in read(D / "FOLD_AUDIT.json")["folds"][:6]:
            tr = expand(f["train"])
            test = expand(f["test"])
            altered = x.copy()
            altered[test] = 1000
            a, _ = weights(altered[tr])
            np.testing.assert_allclose(
                a, self.a["alloc"][test[0] - 285, :35], atol=1e-12, rtol=0
            )

    def test_constant_rejected(self):
        x = self.m["net"][:285].copy()
        x[:, 0] = 0
        with self.assertRaises(ValueError):
            weights(x)

    def test_nav(self):
        for tag in ["base", "delay", "slip3", "fee40"]:
            a = self.a[tag]
            np.testing.assert_allclose(
                a[:, :, 0],
                10000
                + np.cumsum(
                    a[:, :, 2] + a[:, :, 3] - a[:, :, 4] - a[:, :, 5] - a[:, :, 18],
                    axis=0,
                ),
                atol=1e-7,
                rtol=0,
            )

    def test_assigned_net_only(self):
        for j, k in enumerate(keys + ["NESTED"]):
            book = self.a["base"][:, j]
            np.testing.assert_allclose(
                self.a[k + "_fee"].sum(1), book[:, 4] + book[:, 5], atol=1e-8, rtol=0
            )
            np.testing.assert_allclose(
                self.a[k + "_return_net"].sum(1), book[:, 1], atol=1e-11, rtol=0
            )
            np.testing.assert_allclose(
                self.a[k + "_q"].sum(1), book[:, 9:17], atol=1e-8, rtol=0
            )

    def test_block_sampler(self):
        x = self.a["base"][:, [35, 37], 1]
        for b in [7, 14, 28]:
            r = bootstrap(x, b, 60)
            starts = np.random.default_rng(240610 + b).integers(
                len(x), size=(60, len(x) // b + 1)
            )
            for j, v in enumerate(starts):
                ix = ((v[:, None] + np.arange(b)) % len(x)).ravel()[: len(x)]
                y = x[ix]
                target = [sr(y[:, 0]) - sr(y[:, 1]), 36500 * (y[:, 0] - y[:, 1]).mean()]
                np.testing.assert_allclose(r[j, 0], target, rtol=0, atol=1e-10)

    def test_batch(self):
        r = batch(self.a["targets"], self.m["opens"][285:], self.m["fund_unit"][285:])
        np.testing.assert_allclose(r, self.a["base"][:, :, 1], rtol=0, atol=1e-11)

    def test_memory(self):
        sys.path.insert(0, str(W))
        import qfos_memory as mem

        q = mem.Lookup()
        self.assertEqual(len(q.search("failure", limit=0, version="Q24.1")), 36)
        self.assertEqual(len(q.search("trial", limit=0, version="Q24.1")), 325)
        self.assertEqual(q.search("latest", "EQ2")[0]["version"], "Q24")
        self.assertEqual(q.search("latest", "WF_EQ2")[0]["version"], "Q24.1")
        self.assertTrue(q.search("stats", "NESTED", version="Q24.1"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
