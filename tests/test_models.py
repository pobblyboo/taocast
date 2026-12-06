"""Unit tests for taocast.models (stdlib unittest, no network in tests)."""

import unittest

from taocast import models


def _q(base_rate=0.5, resolution=None):
    return {"id": "q-test", "base_rate": base_rate, "resolution": resolution or {}}


def _fake_klines(symbol, interval, limit):
    # 10 closes rising steadily: 100 -> 110 (+10%)
    return [{"close": 100.0 + i, "close_time": i} for i in range(limit)]


def _flat_klines(symbol, interval, limit):
    return [{"close": 100.0, "close_time": i} for i in range(limit)]


class TestBaseRate(unittest.TestCase):
    def test_returns_base_rate(self):
        r = models.BaseRateModel().forecast(_q(0.6))
        self.assertAlmostEqual(r["p"], 0.6)
        self.assertEqual(r["model"], "base_rate")
        self.assertIn("rationale", r)

    def test_clips(self):
        self.assertEqual(models.BaseRateModel().forecast(_q(0.999))["p"], 0.98)
        self.assertEqual(models.BaseRateModel().forecast(_q(0.001))["p"], 0.02)


class TestMomentum(unittest.TestCase):
    def test_rising_market_pushes_up(self):
        r = models.MomentumModel(fetcher=_fake_klines).forecast(_q(0.5))
        self.assertGreater(r["p"], 0.5)
        self.assertLessEqual(r["p"], 0.98)

    def test_flat_market_stays_at_base(self):
        r = models.MomentumModel(fetcher=_flat_klines).forecast(_q(0.5))
        self.assertAlmostEqual(r["p"], 0.5)

    def test_fetch_failure_falls_back(self):
        def boom(symbol, interval, limit):
            raise ConnectionError("no network")

        r = models.MomentumModel(fetcher=boom).forecast(_q(0.42))
        self.assertAlmostEqual(r["p"], 0.42)
        self.assertIn("fell back", r["rationale"])

    def test_uses_question_symbol(self):
        seen = {}

        def spy(symbol, interval, limit):
            seen["symbol"] = symbol
            seen["interval"] = interval
            return _flat_klines(symbol, interval, limit)

        q = _q(0.5, {"kind": "binance_close", "symbol": "ETHUSDT", "interval": "1M", "threshold": 1500})
        models.MomentumModel(fetcher=spy).forecast(q)
        self.assertEqual(seen["symbol"], "ETHUSDT")
        self.assertEqual(seen["interval"], "1M")


class TestEnsemble(unittest.TestCase):
    def test_blend_weight_in_range(self):
        for hk in ("5Aaaa", "5Bbbb", "5Cccc"):
            w = models.hotkey_blend_weight(hk)
            self.assertGreaterEqual(w, 0.35)
            self.assertLessEqual(w, 0.65)

    def test_deterministic_per_hotkey(self):
        self.assertEqual(models.hotkey_blend_weight("5Aaaa"), models.hotkey_blend_weight("5Aaaa"))

    def test_different_hotkeys_differ(self):
        ps = {
            models.EnsembleModel(fetcher=_fake_klines).forecast(_q(0.5), hk)["p"]
            for hk in ("5Aaaa111", "5Bbbb222", "5Cccc333", "5Dddd444", "5Eeee555")
        }
        self.assertGreater(len(ps), 1, "ensemble must differentiate miners")

    def test_range_and_fields(self):
        r = models.EnsembleModel(fetcher=_fake_klines).forecast(_q(0.5), "5Aaaa")
        self.assertGreaterEqual(r["p"], 0.02)
        self.assertLessEqual(r["p"], 0.98)
        self.assertEqual(r["model"], "ensemble")
        self.assertIn("confidence", r)
        self.assertIn("rationale", r)

    def test_fetch_failure_still_returns_near_base(self):
        def boom(symbol, interval, limit):
            raise RuntimeError("down")

        r = models.EnsembleModel(fetcher=boom).forecast(_q(0.44), "5Aaaa")
        # conviction scaling moves p at most 15% of the distance from 0.5
        self.assertGreaterEqual(r["p"], 0.43)
        self.assertLessEqual(r["p"], 0.45)

    def test_fetch_failure_still_differentiates_miners(self):
        def boom(symbol, interval, limit):
            raise RuntimeError("down")

        ps = {
            models.EnsembleModel(fetcher=boom).forecast(_q(0.44), hk)["p"]
            for hk in ("5Aaaa111", "5Bbbb222", "5Cccc333", "5Dddd444", "5Eeee555")
        }
        self.assertGreater(len(ps), 1, "miners must differ even when the feed is down")


if __name__ == "__main__":
    unittest.main()
