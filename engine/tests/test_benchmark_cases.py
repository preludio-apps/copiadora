from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "engine" / "copiadora" / "benchmark_cases.json"
RESULTS = ROOT / "docs" / "BENCHMARK_RESULTS.json"


class BenchmarkThresholdTests(unittest.TestCase):
    @unittest.skipUnless(CASES.exists() and RESULTS.exists(), "benchmark files missing")
    def test_recorded_results_meet_thresholds(self):
        cases = json.loads(CASES.read_text())
        results = json.loads(RESULTS.read_text())
        for case in cases:
            with self.subTest(case=case["name"]):
                result = results[case["name"]]
                self.assertNotIn("error", result)
                self.assertGreaterEqual(
                    result["metrics"]["note_accuracy"], case["min_note_accuracy"]
                )


if __name__ == "__main__":
    unittest.main()
