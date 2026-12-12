from pathlib import Path
import unittest, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from shared import *
from wire import classify, flow, units
from optimizer import solve, confidence
from daily import action, policy_path, multi
from c12_portfolio import match, risk
from micro import predict
import numpy as np


class TestAstra(unittest.TestCase):
    def test_wire(self):
        e = {"e": "trade", "X": "NA", "p": "0", "q": "0"}
        self.assertEqual(classify(e), "NA00")
        self.assertEqual(classify(e | {"q": "0.000"}), "unknown")
        self.assertEqual(classify(e | {"X": "MARKET"}), "badMarket")
        self.assertEqual(
            classify(e | {"X": "MARKET", "q": "1", "p": "NaN"}), "badMarket"
        )
        self.assertEqual(
            classify(e | {"X": "MARKET", "q": ".001", "p": "100"}), "MARKET"
        )

    def test_units(self):
        for k in ["-1", "NaN", ".0001", "Infinity"]:
            with self.assertRaises(ValueError):
                units(k, 1000)

    def test_ofi(self):
        self.assertEqual(flow((1, 1), (3, 4), (1, 3), (3, 3)), 3)
        self.assertEqual(flow((1, 1), (3, 4), (2, 1), (4, 9)), 5)

    def test_edge(self):
        w, hold = action(
            np.array([0.01, 0.02, -0.1, 0.0, 0.1]),
            np.array([0.008, 0.05, 0.01, 0.002, 0]),
            "EDGE",
        )
        np.testing.assert_allclose(w, [0.01, 0.025, -0.1, 0, 0.1])
        self.assertEqual(hold.tolist(), [True, False, False, False, False])

    def test_tiny(self):
        self.assertEqual(
            action(np.array([-1e-19, 0.0]), np.array([-0.001, -0.001]), "EDGE")[
                1
            ].tolist(),
            [True, False],
        )

    def test_mpc_zero(self):
        w, e = solve(np.zeros(8), np.full(8, 0.02), np.eye(8) * 0.001, 0.001, 0.0)
        self.assertLess(max(abs(w)), 1e-9)

    def test_mpc_constraint(self):
        w, e = solve(np.zeros(8), np.full(8, 0.4), np.eye(8) * 0.001, 0.0, 1.0)
        self.assertLessEqual(abs(w).sum(), 1 + 1e-12)
        self.assertLessEqual(risk(w, np.eye(8) * 0.001), 0.06 + 1e-12)
        self.assertLess(max(e[:5]), 1e-6)

    def test_training(self):
        self.assertEqual(confidence(-np.ones(179)), 0.5)
        self.assertEqual(confidence(-np.ones(180)), 0.0)
        self.assertEqual(confidence(np.r_[np.ones(180), -1e10]), 1.0)

    def test_no_label_leak(self):
        x = np.arange(60).reshape(20, 3)
        train = np.arange(20) < 10
        y = np.arange(20.0)
        a = predict(x, y, train, ~train)
        y[~train] = -99
        np.testing.assert_equal(a, predict(x, y, train, ~train))

    def test_match(self):
        a, b = match(
            np.ones((3, 2)), np.zeros((3, 2)), np.tile(np.eye(2), (3, 1, 1)), "risk"
        )
        self.assertEqual(abs(a - b).sum(), 0)

    def test_terminal(self):
        a = multi(
            [np.array([[0.1]])],
            np.array([[100.0], [100.0]]),
            np.array([[0.1]]),
            np.array([[[0.0001]]]),
            10,
        )[0, 0]
        self.assertGreater(a[5], 0)
        self.assertAlmostEqual(a[0] + a[4] + a[5] - a[3], 10000)

    def test_frozen(self):
        for f in (P / "receipts").glob("*_freeze.json"):
            for name, h in load(f)["hashes"].items():
                self.assertEqual(sha(P / name), h)

    def test_authority(self):
        for f in [
            P / "design.json",
            Q / "Q19_ACCEPTANCE.json",
            B / "Q18_ACCEPTANCE.json",
        ]:
            self.assertEqual(load(f)["authority"], 0)
