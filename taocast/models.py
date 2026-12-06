"""TaoCast forecasting models (v0.2.0): real ensemble, CPU-only, no GPU.

Three models, all returning a dict with ``p`` in [0.02, 0.98],
``confidence`` in [0, 1], a short ``rationale`` and the model ``name``:

- :class:`BaseRateModel` — the question's base rate (prior belief).
- :class:`MomentumModel` — adjusts the base rate by recent price momentum
  read from Binance public klines (no API key). A failed fetch falls back
  to the base rate and never crashes the miner.
- :class:`EnsembleModel` — weighted blend of the two. The blend weight is
  derived deterministically from the miner's hotkey, so different miners
  genuinely disagree instead of returning the same number with an offset.
"""

from __future__ import annotations

import hashlib
import json
import math
import urllib.error
import urllib.request

P_MIN = 0.02
P_MAX = 0.98

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


def clip_p(p: float) -> float:
    """Clamp a probability into the allowed forecast range."""
    return min(max(float(p), P_MIN), P_MAX)


def hotkey_blend_weight(hotkey_ss58: str) -> float:
    """Deterministic BaseRate weight in [0.35, 0.65] from a hotkey.

    The Momentum weight is ``1 - w``. Same hotkey always gets the same
    blend; different hotkeys get different blends.
    """
    digest = hashlib.sha256(f"ensemble:{hotkey_ss58}".encode()).digest()
    frac = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
    return 0.35 + 0.30 * frac


def fetch_klines(symbol: str, interval: str, limit: int = 10, timeout: int = 10) -> list[dict]:
    """Fetch recent klines from Binance public API (no key needed).

    Returns a list of ``{"close": float, "close_time": int}`` dicts,
    oldest first. Raises on any network/parse failure — callers decide
    how to fall back.
    """
    url = f"{BINANCE_KLINES_URL}?symbol={symbol}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "TaoCast/0.2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read())
    out = []
    for row in raw:
        out.append({"close": float(row[4]), "close_time": int(row[6])})
    return out


class BaseRateModel:
    """Prior-only forecast: the question's base rate."""

    name = "base_rate"

    def forecast(self, question: dict, hotkey_ss58: str = "") -> dict:
        p = clip_p(question["base_rate"])
        return {
            "p": round(p, 4),
            "confidence": 0.6,
            "rationale": f"base rate {question['base_rate']:.2f} (prior, no market signal)",
            "model": self.name,
        }


class MomentumModel:
    """Base rate adjusted by recent price momentum (Binance klines).

    Momentum is the return over the fetched window; it is squashed with
    tanh so extreme moves cannot push the forecast to the rails.
    ``fetcher`` is injectable for tests: ``fetcher(symbol, interval, limit)``.
    """

    name = "momentum"

    def __init__(self, fetcher=None, window: int = 10, sensitivity: float = 2.0):
        self.fetcher = fetcher or fetch_klines
        self.window = window
        self.sensitivity = sensitivity

    def _symbol_interval(self, question: dict) -> tuple[str, str]:
        cfg = question.get("resolution") or {}
        if cfg.get("kind") == "binance_close":
            return cfg.get("symbol", "BTCUSDT"), cfg.get("interval", "1w")
        return "BTCUSDT", "1w"

    def forecast(self, question: dict, hotkey_ss58: str = "") -> dict:
        base = clip_p(question["base_rate"])
        symbol, interval = self._symbol_interval(question)
        try:
            klines = self.fetcher(symbol, interval, self.window)
            closes = [k["close"] for k in klines if k["close"] > 0]
            if len(closes) < 2:
                raise ValueError("not enough klines")
            ret = closes[-1] / closes[0] - 1.0
            adj = 0.25 * math.tanh(self.sensitivity * ret)
            p = clip_p(base + adj)
            return {
                "p": round(p, 4),
                "confidence": round(min(0.5 + abs(ret) * 2.0, 0.9), 2),
                "rationale": (
                    f"{symbol} {interval} return {ret:+.1%} over {len(closes)} candles; "
                    f"base {base:.2f} -> {p:.2f}"
                ),
                "model": self.name,
            }
        except Exception as exc:  # noqa: BLE001 - any fetch failure -> base rate
            return {
                "p": round(base, 4),
                "confidence": 0.5,
                "rationale": f"momentum fetch failed ({exc}); fell back to base rate {base:.2f}",
                "model": self.name,
            }


class EnsembleModel:
    """Deterministic per-hotkey blend of BaseRate + Momentum.

    Two per-hotkey parameters, both derived from the hotkey hash:
    - ``w_base``: the BaseRate/Momentum blend weight (Momentum gets 1 - w).
    - ``conviction`` in [0.85, 1.15]: how strongly the miner pushes its
      blended probability away from 0.5. This keeps miners genuinely
      different even when the momentum feed is down and both models fall
      back to the same base rate (e.g. Binance geo-blocked, HTTP 451).
    """

    name = "ensemble"

    def __init__(self, fetcher=None):
        self.base = BaseRateModel()
        self.momentum = MomentumModel(fetcher=fetcher)

    @staticmethod
    def conviction(hotkey_ss58: str) -> float:
        digest = hashlib.sha256(f"conviction:{hotkey_ss58}".encode()).digest()
        frac = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
        return 0.85 + 0.30 * frac

    def forecast(self, question: dict, hotkey_ss58: str = "") -> dict:
        w_base = hotkey_blend_weight(hotkey_ss58)
        w_mom = 1.0 - w_base
        fb = self.base.forecast(question, hotkey_ss58)
        fm = self.momentum.forecast(question, hotkey_ss58)
        blended = w_base * fb["p"] + w_mom * fm["p"]
        conv = self.conviction(hotkey_ss58)
        p = clip_p(0.5 + (blended - 0.5) * conv)
        conf = round(w_base * fb["confidence"] + w_mom * fm["confidence"], 2)
        return {
            "p": round(p, 4),
            "confidence": conf,
            "rationale": (
                f"ensemble w_base={w_base:.2f} w_mom={w_mom:.2f} conviction={conv:.2f}; "
                f"base={fb['p']:.2f}, momentum={fm['p']:.2f} ({fm['rationale']})"
            ),
            "model": self.name,
        }


def forecast(question: dict, hotkey_ss58: str = "", fetcher=None) -> dict:
    """Convenience: one ensemble forecast for a question + hotkey."""
    return EnsembleModel(fetcher=fetcher).forecast(question, hotkey_ss58)
