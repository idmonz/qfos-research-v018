"""Regression and negative tests for the local private environment."""

from base25 import D, I, W, V, load, np, sys, sha, read
import unittest
from audit25 import flows
from engineering25 import inspect
from economy25 import targets
from verify25 import core, chain

sys.path.insert(0, str(W))
import qfos_memory


class Tests(unittest.TestCase):
    def test_release(self):
        core()

    def test_integrity(self):
        lines = (D / "Q25_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
        for x in (lines[:-1], lines[1:], lines[::-1]):
            with self.assertRaises(ValueError):
                chain(x)

    def test_time(self):
        def quote(t, b="1"):
            return inspect(
                "OKX_quote",
                dict(data=[dict(instId="BTC-USDT", ts=t, bidPx=b, askPx="2")]),
                10000,
            )["valid"]

        self.assertTrue(quote(5000))
        self.assertFalse(quote(4999))
        self.assertFalse(quote(10001))
        self.assertFalse(quote(9900, "3"))

    def test_private(self):
        for n, h in read(D / "Q25_ACCOUNTING.json")["hashes"].items():
            self.assertEqual(sha(I / n), h)
        for n, h in read(D / "REPLAY_RECEIPT.json")["inputs"].items():
            self.assertEqual(sha(D / n), h)
        self.assertEqual(
            sha(V / "FUTURE_OBSERVATION_CONTRACT.json"),
            read(D / "FUTURE_OBSERVATION_CONTRACT_V2.json")["legacy_sha256"],
        )

    def test_trades(self):
        pnl, turn = flows(
            np.array([2.0, 2.0, -1.0, -1.0]), np.array([10.0, 9.0, 12.0, 12.0, 11.0]), 2
        )
        np.testing.assert_allclose(pnl, [4.0, 1.0])
        np.testing.assert_allclose(turn, [20.0, 47.0])

    def test_prefix(self):
        m = load("market.npz")
        book = load("books.npz")
        # Perturb unobserved trailing quotes, flows, vol and rates. No prior target may change.
        for k, step in [("spot", 96), ("um", 96), ("okx", 6), ("dvol", 1)]:
            m[k][-15 * step :, 1:] *= 1.7
        m["funds"][-45:, 1] *= -1
        m["rates"][-15:] += 1.0
        results, _, _ = targets(m)
        for k, x in results.items():
            np.testing.assert_array_equal(x[: -16 * 96], book[k + "_q"][: -16 * 96])

    def test_memory(self):
        q = qfos_memory.Lookup()
        self.assertTrue(q.search("pr", "research#7")["merged"])
        self.assertEqual(q.search("latest", "EQ2", 1)[0]["metrics"]["days"], "1065")
        self.assertEqual(q.search("latest", "Q25_EQ2", 1)[0]["metrics"]["days"], "545")
        self.assertEqual(q.search("failure", "BASIS", 1)[0]["version"], "Q25")

    def test_cash(self):
        b = load("books.npz")
        self.assertGreaterEqual(b["EQ2_CASH"][0, :, 9].min(), 0.0)
        self.assertGreater(
            np.max(abs(b["EQ2_CASH"][0, :, 5] - b["EQ2_RESERVE"][0, :, 5])), 1e-10
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
