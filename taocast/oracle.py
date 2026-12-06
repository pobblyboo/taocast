"""TaoCast resolution oracle (v0.2.0).

``resolve(question, ...)`` turns a question into ground truth from public
sources — never from hardcoded outcomes:

- ``binance_close`` questions: the latest *closed* Binance candle close for
  ``symbol``/``interval`` vs ``threshold``. Outcome 1 iff close > threshold.
- ``manual`` questions (non-price events): the operator supplies the outcome
  plus >= 2 independent evidence sources. Without evidence the question
  stays unresolved — the oracle never guesses.

The Binance fetcher is injectable (``fetcher(url) -> parsed JSON``) so tests
never touch the live API.
"""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"


@dataclass
class Resolution:
    outcome: int | None  # 1 / 0, or None while unresolved
    evidence: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    @property
    def resolved(self) -> bool:
        return self.outcome in (0, 1)


def _default_fetcher(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "TaoCast/0.2.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def _resolve_binance_close(question: dict, fetcher) -> Resolution:
    cfg = question.get("resolution") or {}
    symbol = cfg.get("symbol", "BTCUSDT")
    interval = cfg.get("interval", "1w")
    threshold = cfg.get("threshold")
    if threshold is None:
        return Resolution(None, ["no threshold in resolution config"], [f"Binance {symbol}"])
    url = f"{BINANCE_KLINES_URL}?symbol={symbol}&interval={interval}&limit=2"
    try:
        raw = fetcher(url)
    except Exception as exc:  # noqa: BLE001 - fetch failure -> unresolved, not wrong
        return Resolution(None, [f"Binance fetch failed: {exc}"], [f"Binance {symbol} {interval}"])
    if not raw or len(raw) < 1:
        return Resolution(None, ["Binance returned no klines"], [f"Binance {symbol} {interval}"])
    # Last candle may still be open; use the last *closed* one when available.
    row = raw[-2] if len(raw) >= 2 else raw[-1]
    close = float(row[4])
    outcome = 1 if close > float(threshold) else 0
    return Resolution(
        outcome,
        [f"{symbol} {interval} close {close:,.2f} vs threshold {float(threshold):,.2f} "
         f"-> {'above' if outcome == 1 else 'at/below'}"],
        [f"Binance {symbol} {interval} klines"],
    )


def _resolve_manual(question: dict, manual_outcome, manual_evidence) -> Resolution:
    cfg = question.get("resolution") or {}
    sources = cfg.get("sources") or question.get("resolution_sources") or []
    if manual_outcome is None:
        return Resolution(
            None,
            ["awaiting operator resolution (manual question, no outcome supplied)"],
            list(sources),
        )
    if manual_outcome not in (0, 1):
        raise ValueError(f"manual outcome must be 0 or 1, got {manual_outcome}")
    evidence = list(manual_evidence or [])
    if len(evidence) < 2:
        return Resolution(
            None,
            [f"manual resolution needs >= 2 evidence items, got {len(evidence)}"],
            list(sources),
        )
    return Resolution(int(manual_outcome), evidence, list(sources))


def resolve(question: dict, fetcher=None, manual_outcome=None, manual_evidence=None) -> Resolution:
    """Resolve a question. Returns a Resolution (possibly unresolved)."""
    fetcher = fetcher or _default_fetcher
    cfg = question.get("resolution") or {}
    kind = cfg.get("kind", "manual")
    if kind == "binance_close":
        return _resolve_binance_close(question, fetcher)
    if kind == "manual":
        return _resolve_manual(question, manual_outcome, manual_evidence)
    return Resolution(None, [f"unknown resolution kind: {kind}"], [])
