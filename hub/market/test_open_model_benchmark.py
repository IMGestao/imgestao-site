"""Offline tests for benchmark identity, shortlist and metrics contracts."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hub.market import open_model_benchmark as benchmark


class BenchmarkTests(unittest.TestCase):
    def test_original_cohort_is_required(self):
        data = json.dumps([
            {"id": f"{agency}:{i}", "agency": agency, "title": "Headline", "desc": "Description"}
            for agency in range(6) for i in range(30)
        ]).encode()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "cohort.json"
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                benchmark.cohort(path)
            with patch.object(benchmark, "EXPECTED", hashlib.sha256(data).hexdigest()):
                rows = benchmark.cohort(path)
                self.assertEqual(len(rows), 180)
                self.assertEqual(rows[0]["text"], "Headline Description")

    def test_reranker_keeps_category_indices_and_rejects_invalid_scores(self):
        self.assertEqual(benchmark.rankings([[0.1, 0.4, 0.4]], 1, 19, [[8, 5, 3]]), [[3, 5, 8]])
        with self.assertRaises(ValueError):
            benchmark.rankings([[float("nan")]], 1, 1)
        with self.assertRaises(ValueError):
            benchmark.rankings([], 1, 1)

    def test_aggregate_has_no_news_text_or_independent_accuracy(self):
        rows = [{"agency": "afp", "text": "Private article", "id": "private-id"}]
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for name, model in benchmark.MODELS.items():
                data = {
                    "sample_sha256": benchmark.EXPECTED, "model": model,
                    "stage_wall_seconds": 2, "process_peak_rss_mib": 100,
                    "taxonomies": {
                        "iptc": {"rankings": [[0, 1, 2]], "scores": [[0.8] * 17]},
                        "im": {"rankings": [[1, 2, 3]], "scores": [[0.9] + [0.2] * 18]},
                    },
                }
                benchmark.write_private(directory / f"{name}.json", data)
            report = benchmark.aggregate(directory, rows)
            self.assertEqual(report["strategic_baseline_candidate_pairs"], 1)
            self.assertEqual(report["models"]["reranker"]["im"]["baseline_candidate_pairs_in_top3"], 0)
            self.assertEqual(report["workload"]["reranker_pairs"], 6)
            self.assertIsNone(report["precision_recall_f1"])
            self.assertNotIn("Private article", json.dumps(report))
            self.assertNotIn("private-id", json.dumps(report))


if __name__ == "__main__":
    unittest.main()
