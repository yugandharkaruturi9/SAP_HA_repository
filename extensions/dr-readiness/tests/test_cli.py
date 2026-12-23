# SPDX-License-Identifier: GPL-3.0-or-later
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-01-01T10:00:00Z"


class ValidatorTests(unittest.TestCase):
    def run_file(self, path, as_of=AS_OF):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "validator.py"), str(path), "--as-of", as_of],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.stderr, "")
        return proc.returncode, json.loads(proc.stdout)

    def test_synthetic_fixtures(self):
        for fixture, exitcode, verdict in (
            ("ready", 0, "READY"), ("blocked", 1, "BLOCKED"), ("unknown", 2, "UNKNOWN")
        ):
            with self.subTest(fixture=fixture):
                code, result = self.run_file(ROOT / "examples" / (fixture + ".json"))
                self.assertEqual((code, result["verdict"]), (exitcode, verdict))
                self.assertTrue(result["checks"])

    def run_mutation(self, mutator):
        data = json.loads((ROOT / "examples" / "ready.json").read_text())
        mutator(data)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.json"
            p.write_text(json.dumps(data))
            return self.run_file(p)

    def test_boolean_is_not_numeric(self):
        code, result = self.run_mutation(lambda d: d["objectives"].update(rto_seconds=True))
        self.assertEqual((code, result["verdict"]), (2, "UNKNOWN"))

    def test_failed_gate_overrides_unknown(self):
        def mutation(d):
            d["gates"]["fencing_verified"] = False
            del d["replication"]["observed_at"]
        code, result = self.run_mutation(mutation)
        self.assertEqual((code, result["verdict"]), (1, "BLOCKED"))

    def test_future_evidence_is_unknown(self):
        code, result = self.run_mutation(
            lambda d: d["exercise"].update(observed_at="2026-01-01T10:01:00Z"))
        self.assertEqual((code, result["verdict"]), (2, "UNKNOWN"))

    def test_exceeded_rto_blocked(self):
        code, result = self.run_mutation(lambda d: d["exercise"].update(observed_rto_seconds=121))
        self.assertEqual((code, result["verdict"]), (1, "BLOCKED"))

    def test_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.json"
            p.write_text("{")
            code, result = self.run_file(p)
            self.assertEqual((code, result["verdict"]), (2, "UNKNOWN"))
            self.assertIn("error", result)

    def test_timezone_required(self):
        code, result = self.run_file(ROOT / "examples" / "ready.json", "2026-01-01T10:00:00")
        self.assertEqual((code, result["verdict"]), (2, "UNKNOWN"))


if __name__ == "__main__":
    unittest.main()
