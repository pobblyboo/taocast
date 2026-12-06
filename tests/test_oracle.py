"""Unit tests for taocast.oracle (mock fetcher only — no live Binance)."""

import unittest

from taocast import oracle


def _kline_row(close, close_time=1):
    # Binance klines row: [open_time, open, high, low, close, volume, close_time, ...]
    return [0, "0", "0", "0", str(close), "0", close_time, "0", 0, "0", "0", "0"]


def _binance_fetcher(closes):
    def fetch(url):
        assert "api.binance.com" in url
        return [_kline_row(c, i) for i, c in enumerate(closes)]

    return fetch


class TestBinanceClose(unittest.TestCase):
    def test_above_threshold(self):
        q = {"id": "q1", "resolution": {"kind": "binance_close", "symbol": "BTCUSDT",
                                        "interval": "1w", "threshold": 45000}}
        res = oracle.resolve(q, fetcher=_binance_fetcher([46000, 47000]))
        self.assertTrue(res.resolved)
        self.assertEqual(res.outcome, 1)
        self.assertTrue(res.evidence)

    def test_below_threshold(self):
        q = {"id": "q1", "resolution": {"kind": "binance_close", "symbol": "BTCUSDT",
                                        "interval": "1w", "threshold": 45000}}
        res = oracle.resolve(q, fetcher=_binance_fetcher([44000, 43000]))
        self.assertEqual(res.outcome, 0)

    def test_uses_last_closed_candle(self):
        # last row is the still-open candle; the closed one decides
        q = {"id": "q1", "resolution": {"kind": "binance_close", "symbol": "BTCUSDT",
                                        "interval": "1w", "threshold": 45000}}
        res = oracle.resolve(q, fetcher=_binance_fetcher([46000, 44000]))
        self.assertEqual(res.outcome, 1)

    def test_fetch_failure_unresolved(self):
        def boom(url):
            raise ConnectionError("down")

        q = {"id": "q1", "resolution": {"kind": "binance_close", "symbol": "BTCUSDT",
                                        "interval": "1w", "threshold": 45000}}
        res = oracle.resolve(q, fetcher=boom)
        self.assertFalse(res.resolved)
        self.assertIsNone(res.outcome)


class TestManual(unittest.TestCase):
    def test_resolved_with_two_evidence(self):
        q = {"id": "q2", "resolution": {"kind": "manual", "sources": ["a.gov", "b.org"]}}
        res = oracle.resolve(q, manual_outcome=1, manual_evidence=["a.gov page", "b.org report"])
        self.assertTrue(res.resolved)
        self.assertEqual(res.outcome, 1)
        self.assertEqual(len(res.evidence), 2)

    def test_no_outcome_unresolved(self):
        q = {"id": "q2", "resolution": {"kind": "manual", "sources": ["a.gov", "b.org"]}}
        res = oracle.resolve(q)
        self.assertFalse(res.resolved)

    def test_one_evidence_not_enough(self):
        q = {"id": "q2", "resolution": {"kind": "manual", "sources": ["a.gov", "b.org"]}}
        res = oracle.resolve(q, manual_outcome=1, manual_evidence=["only one"])
        self.assertFalse(res.resolved)

    def test_invalid_outcome_raises(self):
        q = {"id": "q2", "resolution": {"kind": "manual", "sources": ["a.gov"]}}
        with self.assertRaises(ValueError):
            oracle.resolve(q, manual_outcome=2, manual_evidence=["x", "y"])


if __name__ == "__main__":
    unittest.main()
