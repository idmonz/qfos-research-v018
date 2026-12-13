import unittest
import tempfile
from unittest.mock import patch
import bridge as b
from smoke import publish_local
from pathlib import Path
from decimal import Decimal as D


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = b.observation()

    def reject(self, msg, **mut):
        with self.assertRaisesRegex(ValueError, msg):
            b.connect(self.x | mut)

    def test_frozen_signal(self):
        out = b.connect(self.x)
        self.assertEqual(str(out["signal"]["weight"]), "0.015415143186136734")
        self.assertEqual(out["signed_target_btc"], D(".001"))
        self.assertEqual(out["initial_usdt"], out["notional_usdt"])
        self.assertEqual(out["one_way_fee_usdt"], out["notional_usdt"] * D(".0005"))
        self.assertEqual(self.x["source_stats"]["closed_bars"], 3)
        self.assertEqual(self.x["source_stats"]["excluded_na00"], 776)

    def test_no_lookahead(self):
        self.reject("receive clock", available=self.x["decision"])
        self.reject("receive clock", received=self.x["decision"] + 1)
        self.reject("bar clock", bar_end=self.x["decision"] + 100)
        self.reject("bar clock", day=self.x["decision"] + 1)

    def test_units(self):
        for k, v in [
            ("symbol", "BTCUSDC"),
            ("kind", "INVERSE"),
            ("volume_unit", "USDT"),
            ("quote_volume_unit", "BTC"),
            ("quote", "USD"),
        ]:
            self.reject("unit", **{k: v})
        self.reject("volume", volume=self.x["turnover"], turnover=self.x["volume"])

    def test_funding(self):
        for sign in [-1, 1]:
            for rate in ["0.0001", "-0.0001"]:
                val = b.settle(self.x | dict(funding=rate), D(1), D(50000), sign)
                self.assertAlmostEqual(float(val), -sign * float(rate) * 50000)
        self.reject("settlement", funding_known=self.x["decision"])
        with patch.object(b, "funding_pnl", return_value=0.01):
            self.reject("funding sign")

    def test_cost(self):
        self.reject("cost basis", basis="ROUND_TRIP")
        self.reject("cost basis", fee_bps="10")

    def test_collateral(self):
        self.reject("duplicate capital", cash="20000")
        self.reject("duplicate capital", collateral="10001")
        self.reject("margin", collateral="1")

    def test_expiry(self):
        self.reject("receive clock", depth_clock=self.x["decision"] - 1001)
        self.reject("bar clock", bar_end=self.x["decision"] - 900001)

    def test_missing(self):
        self.reject("feature", flow=None)
        self.reject("feature", resilience=[])
        self.reject("quality", qa="REVIEW")
        self.reject("quality", batch=2669, strict="QUARANTINED")
        self.reject("quality", bad_lines=1)
        self.reject("volume", volume="NaN")

    def test_no_order(self):
        result = b.connect(self.x)
        self.assertEqual(
            (result["order_quantity"], result["action"], result["order_calls"]),
            (0, "NO_TRADE", 0),
        )
        with self.assertRaises(PermissionError):
            b.gate(b.AUTH)
        for k in b.AUTH:
            self.reject("authority", authority=b.AUTH | {k: 1})
        self.reject("authority", authority={})

    def test_offline(self):
        import socket

        with self.assertRaises(PermissionError):
            socket.getaddrinfo("localhost", 0)

    def test_recovery(self):
        with tempfile.TemporaryDirectory(dir=b.R / "private") as tmp:
            p = Path(tmp) / "test.json"
            self.assertEqual(publish_local(p, b"{}"), "CREATED")
            self.assertEqual(publish_local(p, b"{}"), "DUPLICATE_VERIFIED")
            with self.assertRaisesRegex(ValueError, "conflicting receipt"):
                publish_local(p, b"[]")
            self.assertEqual(p.read_bytes(), b"{}")

    def test_inverse(self):
        self.assertEqual(b.inverse()["btc_maintenance"], D(".00002"))
        with self.assertRaises(ValueError):
            b.inverse(1.5)

    def test_repair(self):
        q = []
        bars = b.lab.aggregate_m3_records(
            [
                (i, dict(type="trade", event=dict(p=p, q="1", T=15, t=i)))
                for i, p in enumerate(["0", "11", "-1", "10", "NaN"], 1)
            ],
            coverage_start_ms=0,
            coverage_end_ms=899999,
            source_available_at_ms=900003,
            source_batch_key="fixture",
            source_batch_sha256="1" * 64,
            quarantine_lines=q,
        )
        self.assertEqual(q, [1, 3, 5])
        self.assertEqual(D(bars[0]["low"]), D(10))
        self.assertEqual(D(bars[0]["volume_quote"]), D(21))

    def test_no_inferred_rpi(self):
        self.assertIsNone(b.rpi_quantity({"q": "1"})["normal_qty"])
        with self.assertRaises(ValueError):
            b.rpi_quantity({"q": "1", "nq": "2"})

    def test_tick_filter(self):
        self.reject("instrument filters", price="77239.31")

    def test_feature_lineage(self):
        # Flow can invalidate eligibility, but never retunes a frozen historical weight.
        self.assertNotEqual(
            b.signal(self.x)["context"],
            b.signal(self.x | dict(flow=1 + self.x["flow"]))["context"],
        )
        self.assertEqual(
            b.signal(self.x)["weight"],
            b.signal(self.x | dict(flow=1 + self.x["flow"]))["weight"],
        )
