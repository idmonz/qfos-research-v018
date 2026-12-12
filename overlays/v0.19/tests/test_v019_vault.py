"""Focused synthetic controls for the additive v0.19 data-export gate."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))

from export_research_vault import BAR, Book, TRADE_BAD, trade_quality, venue_clock
from vault_core import canonical, decode, make_shards, read_shards


class TestVaultExport(unittest.TestCase):
    def test_canonical_order_and_numeric_strings(self):
        self.assertEqual(canonical({"9": "1.00", "11": "한글", "ü": 12, "x": None}),
                         '{"11":"한글","9":"1.00","x":null,"ü":12}'.encode())
        for value in (1.0, float("nan"), 2**53):
            with self.subTest(value=value), self.assertRaises(ValueError):
                canonical(value)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            decode(b'{"a":1,"a":1}')

    def sample(self, path):
        data = make_shards(path, "test", "DATA", [{"i": i} for i in range(101)], ["a"])
        return {"dataset_id": "test", "authority": 0, "datasets": [data]}

    def test_shards_contiguous_and_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self.sample(root)
            out = read_shards(root, manifest)
            self.assertEqual(out["shards"], 2)
            self.assertEqual(out["rows_by_kind"], {"DATA": 101})
            (root/"DATA.00001.json").unlink()
            with self.assertRaises(FileNotFoundError):
                read_shards(root, manifest)

    def test_hash_and_duplicate_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = self.sample(root)
            file = root/"DATA.00001.json"
            value = file.read_bytes()
            file.write_bytes(value+b" ")
            with self.assertRaisesRegex(ValueError, "hash"):
                read_shards(root, manifest)
            file.write_bytes(value)
            entry = manifest["datasets"][0]
            entry["chunks"][1] = entry["chunks"][0]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                read_shards(root, manifest)

    def test_oversized_row_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "size bound"):
                make_shards(Path(temp), "test", "DATA", ["x"*65536], ["a"])

    def test_f2_rejects_future_and_preclose_availability(self):
        t = 3*BAR
        c = t+BAR-1
        leg = dict(open_time_ms=t, close_time_ms=c, available_at_ms=t+BAR)
        self.assertEqual(venue_clock(leg, "BYBIT", t, c, c+100), t+BAR)
        for bad in (t+BAR-1, c+101):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "venue clocks"):
                venue_clock(leg | {"available_at_ms": bad}, "BYBIT", t, c, c+100)

    def test_missing_root_and_depth_sequence_gap(self):
        first = {"U": 9, "u": 11, "pu": 8, "b": [], "a": []}
        book = Book()
        with self.assertRaisesRegex(ValueError, "missing root"):
            book.depth(first)
        book.snapshot({"lastUpdateId": 10, "bids": [["100.0", "2"]], "asks": [["101.0", "3"]]})
        book.depth(first)
        with self.assertRaisesRegex(ValueError, "previous final"):
            book.depth(first | {"U": 13, "u": 13, "pu": 12})
        self.assertEqual(book.last_id, 11)

    def test_invalid_trade_flag_does_not_rewrite_decimal(self):
        value = {"p": "0.00", "q": "0.00400"}
        before = json.dumps(value)
        self.assertEqual(trade_quality(value), [TRADE_BAD])
        self.assertEqual(trade_quality({"p": "100.0", "q": "0.00400"}), [])
        self.assertEqual(json.dumps(value), before)


if __name__ == "__main__":
    unittest.main()
