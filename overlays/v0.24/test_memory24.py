"""New integration checks for the common CLI. Existing frozen regression suite remains independent."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import qfos_memory as m


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.home = Path(cls.temp.name)
        src = m.Lookup()
        cls.base = src.engine.D
        for p in [*m.read(cls.base / "SHA256.json"), "SHA256.json"]:
            dst = cls.home / cls.base.relative_to(ROOT) / p
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cls.base / p, dst)
        for folder, spec in src.specs:
            for n in ["MEMORY_APPROVED.json", *[x["name"] for x in spec["sources"]]]:
                dst = cls.home / folder.relative_to(ROOT) / n
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(folder / n, dst)
        shutil.copyfile(
            src.seed / "MEMORY_ARCHIVE.json",
            cls.home / src.seed.relative_to(ROOT) / "MEMORY_ARCHIVE.json",
        )
        shutil.copyfile(ROOT / "qfos_memory.py", cls.home / "qfos_memory.py")
        cls.initial = {
            p.name: m.digest(p.read_bytes())
            for p in (cls.home / cls.base.relative_to(ROOT)).iterdir()
        }

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.mem = m.Lookup(self.home)
        self.mem.store = m.Store(self.home / ("cache_" + self._testMethodName))
        self.graph = self.home / "graph.json"
        self.graph.write_bytes(m.encoded(self.mem.graph))

    def load(self):
        obj = m.Lookup(self.home)
        obj.store = self.mem.store
        obj.head, obj.index, obj.mode = obj.store.get()
        return obj

    def test_external_update_no_frozen_writes(self):
        self.mem.update(self.graph)
        obj = self.load()
        self.assertEqual(obj.mode, "CURRENT")
        self.assertEqual(
            {p.name: m.digest(p.read_bytes()) for p in obj.engine.D.iterdir()},
            self.initial,
        )
        self.assertTrue(obj.update(self.graph)["unchanged"])

    def test_uid_separation(self):
        rows = self.mem.search("portfolio", "EQ1", 0)
        exact = [r for r in rows if r["id"] == "EQ1"]
        self.assertTrue(
            {"Q18", "Q20", "Q21-review", "Q22", "Q23"} <= {r["version"] for r in exact}
        )
        self.assertEqual(len(exact), len({r["uid"] for r in exact}))
        for r in exact:
            self.assertIn(r["commit"], r["uid"])
            self.assertIn(r["version"], r["uid"])
        self.assertEqual(self.mem.search("uid", exact[0]["uid"]), exact[0])

    def test_latest(self):
        records = self.mem.search("latest", "EQ2")
        self.assertTrue(records)
        self.assertEqual(records[0]["id"], "EQ2")
        self.assertEqual(
            records[0]["version"],
            max(
                (r["version"] for r in self.mem.mount["portfolio"] if r["id"] == "EQ2"),
                key=m.numeric,
            ),
        )
        self.assertTrue(
            all(
                r["version"] == "Q22"
                for r in self.mem.search("portfolio", "EQ1", version="Q22")
            )
        )

    def test_non_main_drift(self):
        self.mem.update(self.graph)
        obj = self.load()
        entry = next(
            x
            for x in obj.search("frontier", "microstructure", 50)
            if x["repo"] == "lab" and x["pr"] == 109
        )
        self.assertEqual(entry["status"], "VERIFIED_REUSABLE")
        graph = m.read(self.graph)
        graph["core"]["lab"]["branches"][entry["branch"]] = "d" * 40
        self.graph.write_bytes(m.encoded(graph))
        self.assertEqual(obj.update(self.graph)["changed"], 1)
        item = self.load().module(entry)
        self.assertEqual(item["status"], "PIN_ONLY_REVIEW_REF")
        self.assertNotEqual(item["at_snapshot"], item["commit"])

    def test_archived_merged_survives(self):
        graph = m.read(self.graph)
        repo = graph["core"]["quant"]
        n = "123"
        a = repo["pr"][n]
        branch = a["head"]
        repo["branches"].pop(branch)
        a.update(state="closed", merged=True, draft=False)
        self.graph.write_bytes(m.encoded(graph))
        self.mem.update(self.graph)
        obj = self.load()
        history = [
            x
            for x in obj.search("branch", branch, 0)
            if x["branch"] == branch and x["commit"] == a["head_sha"]
        ]
        self.assertTrue(any(v["archived"] and n in v["merged_pr"] for v in history))
        self.assertTrue(obj.search("pr", "quant#123")["merged"])
        self.assertTrue(obj.search("events", "REF_REMOVED"))

    def test_corrupt_current(self):
        first = self.mem.update(self.graph)["head"]
        obj = self.load()
        graph = m.read(self.graph)
        graph["core"]["lab"]["branches"]["temporary"] = "a" * 40
        self.graph.write_bytes(m.encoded(graph))
        second = obj.update(self.graph)["head"]
        (obj.store.root / (second + ".json")).write_bytes(b"{")
        recovered = self.load()
        self.assertEqual((recovered.head, recovered.mode), (first, "PREVIOUS"))
        self.assertEqual(
            recovered.search("frontier", "microstructure")[0]["status"],
            "PIN_ONLY_REVIEW_REF",
        )
        recovered.update(self.graph)
        self.assertEqual(self.load().mode, "CURRENT")

    def test_interrupted_publication(self):
        first = self.mem.update(self.graph)["head"]
        obj = self.load()
        graph = m.read(self.graph)
        graph["core"]["lab"]["branches"]["temporary"] = "e" * 40
        self.graph.write_bytes(m.encoded(graph))
        original = os.replace

        def fail(src, dst):
            if Path(dst).name == "CURRENT":
                raise OSError("injected before final pointer swap")
            original(src, dst)

        with patch("qfos_memory.os.replace", fail):
            self.assertRaises(OSError, obj.update, self.graph)
        self.assertEqual(self.load().head, first)

    def test_incomplete_remote_data(self):
        first = self.mem.update(self.graph)["head"]
        obj = self.load()
        graph = m.read(self.graph)
        del graph["core"]["lab"]
        self.graph.write_bytes(m.encoded(graph))
        self.assertRaises(ValueError, obj.update, self.graph)
        self.assertEqual(self.load().head, first)

    def test_concurrent_generation(self):
        self.mem.update(self.graph)
        self.assertRaises(ValueError, self.mem.update, self.graph)

    def test_extra_version_no_registration(self):
        p = self.home / "overlays/v7.99"
        p.mkdir(exist_ok=True)
        (p / "Q799_PORTFOLIO_COMPARISONS.csv").write_text("model\nEQ2\n")
        self.assertNotEqual(
            m.Lookup(self.home).search("latest", "EQ2")[0]["version"], "Q799"
        )

    def test_protected_not_served(self):
        self.assertEqual(self.mem.search("pr", "quant#48"), {})
        self.assertFalse(
            any(not m.safe(x["branch"]) for x in self.mem.branch_records())
        )

    def test_q23_history(self):
        self.assertEqual(len(self.mem.search("history", limit=0)), 48)
        self.assertEqual(
            self.mem.search("history", "44")["path"],
            "P0P1_REPRODUCIBILITY_REPORT_KO.md",
        )
        self.assertIn(
            122, [a.get("pr") for a in self.mem.search("solution", "Ruff SIM102")]
        )

    def test_main_reachability_vs_pr_state(self):
        merged = self.mem.search("pr", "research#6")
        closed = self.mem.search("pr", "research#5")
        self.assertTrue(merged["merged"])
        self.assertFalse(closed["merged"])
        self.assertEqual(closed["state"], "closed")
        self.assertTrue(closed["integration_receipt"]["reachable"])
        self.assertEqual(
            merged["integration_receipt"]["main"], closed["integration_receipt"]["main"]
        )
        self.assertIn(
            "research#5",
            self.mem.search("branch", "research/v022-convergence")[0]["integrated_via"],
        )

    def test_source_drift_rejected(self):
        p = self.home / "overlays/v0.24/Q24_PREREGISTRATION.json"
        prev = p.read_bytes()
        try:
            p.write_bytes(prev + b" ")
            with self.assertRaisesRegex(ValueError, "source drift"):
                m.Lookup(self.home)
        finally:
            p.write_bytes(prev)

    def test_method_override_with_old_evidence_retained(self):
        for name in ("HMM", "ERC"):
            active = self.mem.search("method", name)[0]
            self.assertEqual(active["version"], "Q24")
            self.assertEqual(active["economic_superiority"], "NOT_ESTABLISHED")
            self.assertEqual(active["long_replay"], "PASS")
            historical = self.mem.search("method", name, version="Q23")[0]
            self.assertTrue(historical["historical_only"])
            self.assertEqual(historical["recheck_method_uid"], active["uid"])

    def test_portfolio_failures_link_to_statistics(self):
        books = self.mem.search("portfolio", limit=0, version="Q24")
        self.assertEqual(len(books), 11)
        selected = self.mem.search("failure", limit=0, version="Q24")
        self.assertEqual(len(selected), 9)
        for row in selected:
            related = self.mem.search("uid", row["stat_uid"])
            self.assertEqual(related["id"], row["id"])
            self.assertIs(related["result"]["pass"], False)
            self.assertEqual(row["failed_gates"], related["result"]["failed_gates"])
        for model in ("D", "EQ1", "EQ2", "EQ2_BAND"):
            self.assertEqual(self.mem.search("latest", model)[0]["version"], "Q24")
            self.assertTrue(self.mem.search("cost", model, version="Q24"))
        self.assertTrue(self.mem.search("matched", "EQ1_RB", version="Q24"))
        self.assertTrue(self.mem.search("trial", "EQ1_RB", version="Q24"))

    def test_recent_alert_first(self):
        self.assertTrue(self.mem.index["events"])
        self.assertEqual(
            self.mem.search("events", limit=1)[0], self.mem.index["events"][-1]
        )

    def test_command_clean_process(self):
        proc = subprocess.check_output(
            [sys.executable, "-B", "qfos_memory.py", "start", "Ruff SIM102"],
            cwd=self.home,
            env=dict(os.environ, PYTHONUTF8="1"),
        )
        x = json.loads(proc)
        self.assertEqual(x["preflight"]["frozen_engine"]["records"], 343)
        self.assertEqual(x["preflight"]["authority"], 0)
        self.assertTrue(any(r.get("pr") == 122 for r in x["solution"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
