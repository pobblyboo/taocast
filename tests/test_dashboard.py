"""Unit tests for taocast.dashboard (render only — no files needed)."""

import json
import os
import tempfile
import unittest

from taocast import dashboard

SAMPLE = {
    "title": "TaoCast round — netuid 675 (testnet)",
    "netuid": 675,
    "generated_at": "2026-12-06T00:00:00+00:00",
    "questions_resolved": 2,
    "rounds": [
        {"question_id": "q-btc-45k", "question_text": "Will BTC close above $45k?",
         "category": "crypto", "outcome": 0, "consensus": 0.45,
         "forecasts": [{"miner": "5MinerA", "p": 0.4}, {"miner": "5MinerB", "p": 0.5}]},
        {"question_id": "q-fed-jan27", "question_text": "Will the Fed cut?",
         "category": "makro", "outcome": 1, "consensus": 0.6,
         "forecasts": [{"miner": "5MinerA", "p": 0.65}]},
    ],
    "leaderboard": [
        {"miner": "5MinerA", "composite": 0.8, "brier_reward": 0.9,
         "calibration_reward": 0.5, "uniqueness_bonus": 0.1, "forecasts": 2},
        {"miner": "5MinerB", "composite": 0.6, "brier_reward": 0.7,
         "calibration_reward": 0.5, "uniqueness_bonus": 0.0, "forecasts": 1},
    ],
    "weights": {"5MinerA": 40000, "5MinerB": 25535},
}


class TestDashboard(unittest.TestCase):
    def test_render_contains_leaderboard(self):
        out = dashboard.render(SAMPLE)
        self.assertIn("5MinerA", out)
        self.assertIn("0.800", out)
        self.assertIn("40000", out)

    def test_render_contains_questions(self):
        out = dashboard.render(SAMPLE)
        self.assertIn("q-btc-45k", out)
        self.assertIn("q-fed-jan27", out)
        self.assertIn("crypto", out)

    def test_render_is_standalone_html(self):
        out = dashboard.render(SAMPLE)
        self.assertIn("<!DOCTYPE html>", out)
        self.assertIn("<style>", out)
        self.assertNotIn("http://", out.replace("http://www.w3.org", ""))

    def test_generate_writes_file(self):
        with tempfile.TemporaryDirectory() as td:
            results_path = os.path.join(td, "results.json")
            out_path = os.path.join(td, "sub", "dashboard.html")
            with open(results_path, "w") as fh:
                json.dump(SAMPLE, fh)
            got = dashboard.generate(results_path, out_path)
            self.assertEqual(got, out_path)
            with open(out_path) as fh:
                self.assertIn("5MinerB", fh.read())

    def test_empty_results_renders(self):
        out = dashboard.render({"rounds": [], "leaderboard": [], "weights": {}})
        self.assertIn("no miners yet", out)
        self.assertIn("no rounds yet", out)


if __name__ == "__main__":
    unittest.main()
