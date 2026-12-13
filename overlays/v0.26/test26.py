import unittest, sys
from decimal import Decimal
from zipfile import ZipFile
from common26 import W, D, P, read, csv, np, sha, load
from engine26 import pmt
from verify26 import chain, verify, rows

sys.path.insert(0, str(W))
import qfos_memory as qm


class Tests(unittest.TestCase):
    def test_accept(self):
        verify()

    def test_temporal(self):
        x = np.array([1.0, 2.0, 5.0, 7.0, 2.0, 3.0, 5.0] * 100)
        y = x.copy()
        y[300:] *= 3
        np.testing.assert_array_equal(pmt(x)[:300], pmt(y)[:300])

    def test_replay(self):
        for n, h in read(D / "REPLAY.json")["identical"].items():
            self.assertEqual(sha(D / n), h)

    def test_chain(self):
        a = (D / "Q26_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()
        for x in [a[1:], a[:-1], a[:3] + a[4:]]:
            with self.assertRaises(ValueError):
                chain(x)

    def test_coverage(self):
        e = read(D / "EXECUTION.json")["counts"]
        self.assertEqual(e["priced"] + e["post_gap"], e["signal"])
        self.assertEqual(4, e["post_gap"])
        self.assertFalse(read(D / "EXECUTION.json")["identified"])

    def test_wallet(self):
        t = load("ledger.npz")
        self.assertGreater(t["INVERSE"][0, -1, 0], 10000)
        self.assertEqual(len(t["t"]), 514 * 24 + 1)
        self.assertEqual(len(rows("RESULTS.csv")), 25)

    def test_rate_coverage(self):
        api = {
            r["fundingTime"]: Decimal(r["fundingRate"])
            for i in [0, 1]
            for r in read(P / f"fund{i}.json")
        }
        a = {}
        for f in P.glob("fundingRate*.zip"):
            with ZipFile(f) as z:
                for row in csv.DictReader(
                    z.read(z.namelist()[0]).decode().splitlines()
                ):
                    a[int(row["calc_time"])] = Decimal(row["last_funding_rate"])
        self.assertEqual(len(a), 1511)
        self.assertTrue(all(api[k] == v for k, v in a.items()))
        slots = {k // 28800000 for k in api}
        self.assertEqual(
            [
                x
                for x in range(1738368000000, 1782864000000, 28800000)
                if x // 28800000 not in slots
            ],
            [1782806400000],
        )

    def test_memory(self):
        q = qm.Lookup()
        self.assertTrue(q.search("pr", "research#8")["merged"])
        self.assertEqual(
            q.search("latest", "Q25_STATE_PINE", 1)[0]["metrics"]["official"],
            "UNRESOLVED",
        )
        self.assertEqual(q.search("latest", "Q26_GATE", 1)[0]["metrics"]["days"], "514")
        self.assertEqual(q.search("latest", "EQ2", 1)[0]["metrics"]["days"], "1065")

    def test_pilot(self):
        a = read(D / "PILOT.json")
        self.assertTrue(a["restart_distinct"])
        self.assertFalse(a["continuous"])
        self.assertEqual(len(a["market"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
