import unittest, tempfile, sys, subprocess, json, shutil
from pathlib import Path
from memory import D, search, audit, regression, get, pin


class Tests(unittest.TestCase):
    def test_pin(self):
        self.assertIn(122, [r["pr"] for r in search("solution", "Ruff SIM102")])

    def test_runner(self):
        self.assertEqual(search("solution", "CRLF")[0]["pr"], 50)

    def test_lineage(self):
        self.assertEqual(search("lineage", "EQ2_REPLACE_L")[0]["parent"], ["EQ2", "L"])

    def test_prior_failure(self):
        self.assertEqual(search("failure", "U08V")[0]["id"], "U08V")

    def test_portfolio(self):
        self.assertEqual(
            {v["version"] for v in search("portfolio", "EQ1", 20) if v["id"] == "EQ1"},
            {"Q22", "Q23"},
        )

    def test_non_main(self):
        a = search("frontier", "microstructure", 20)
        self.assertTrue(
            any(
                v["repo"] == "lab" and v["pr"] == 109 and v["branch"] != "main"
                for v in a
            )
        )

    def test_risk(self):
        self.assertTrue(search("mechanism", "abstention"))
        self.assertTrue(search("method", "timing"))

    def test_ancestry(self):
        self.assertIn(
            "31d8365704a875c308ee0142b900f65e38c1fe2b",
            search("pr", "quant#124")["parents"],
        )

    def test_registration(self):
        self.assertEqual(audit()["records"], 343)

    def test_bad_update(self):
        self.assertIn(
            "RUFF_PIN_LOST",
            regression(
                "quant", "integration/research-foundation", "1", "2", "ruff>=0.5"
            ),
        )
        self.assertFalse(
            regression(
                "quant", "integration/research-foundation", "2", "2", "ruff==0.16.0"
            )
        )

    def test_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x"
            p.write_text("changed")
            self.assertRaises(
                ValueError, pin, {"id": "x", "sha256": "0" * 64}, p.parent
            )

    def test_report44(self):
        self.assertEqual(
            search("history", "44")["path"], "P0P1_REPRODUCIBILITY_REPORT_KO.md"
        )

    def test_no_protected(self):
        self.assertFalse(
            any(v["status"] == "PROTECTED" for v in search("branch", "basis", 500))
        )

    def test_new_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "overlays/v0.23"
            dst.mkdir(parents=True)
            for n in [
                *D.glob("*.json"),
                D / "memory.py",
                D / "Q23_LOCAL_TRIAL_LEDGER.jsonl",
            ]:
                shutil.copyfile(n, dst / n.name)

            def call(*a):
                return json.loads(
                    subprocess.check_output(
                        [sys.executable, "-B", "overlays/v0.23/memory.py", *a], cwd=tmp
                    )
                )

            self.assertIn(
                122, [a["pr"] for a in call("start", "Ruff SIM102")["solution"]]
            )
            self.assertTrue(call("frontier", "microstructure"))
            self.assertTrue(call("failure", "U08V"))
            self.assertEqual(call("portfolio", "EQ1")[0]["id"], "EQ1")
            self.assertEqual(call("lineage", "EQ1")[0]["id"], "EQ1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
