"""TaoCast question bank (v0.2.0).

Each question has a category, a public resolution source and a base rate
the ensemble miner starts from. ``resolution`` tells the oracle how to
resolve it:

- ``{"kind": "binance_close", "symbol", "interval", "threshold"}`` — the
  latest closed Binance candle close vs the threshold.
- ``{"kind": "manual", "sources": [...]}`` — operator-supplied outcome
  with >= 2 independent evidence sources.

Real questions are issued by the validator with a deadline; resolution
reads >= 2 independent public sources.
"""

from __future__ import annotations

QUESTIONS = [
    {
        "id": "q-fed-jan27",
        "text": "Will the Fed cut rates at its January 2027 meeting?",
        "category": "makro",
        "resolution_sources": ["federalreserve.gov", "FRED (FEDFUNDS)"],
        "resolution": {"kind": "manual", "sources": ["federalreserve.gov", "FRED (FEDFUNDS)"]},
        "resolves_at": "2027-01-27",
        "base_rate": 0.55,
    },
    {
        "id": "q-btc-45k",
        "text": "Will BTC close the week above $45,000?",
        "category": "crypto",
        "resolution_sources": ["Binance BTC/USDT weekly close"],
        "resolution": {"kind": "binance_close", "symbol": "BTCUSDT", "interval": "1w", "threshold": 45000},
        "resolves_at": "2026-12-13",
        "base_rate": 0.45,
    },
    {
        "id": "q-eth-1500",
        "text": "Will ETH close December 2026 above $1,500?",
        "category": "crypto",
        "resolution_sources": ["Binance ETH/USDT monthly close"],
        "resolution": {"kind": "binance_close", "symbol": "ETHUSDT", "interval": "1M", "threshold": 1500},
        "resolves_at": "2026-12-31",
        "base_rate": 0.40,
    },
    {
        "id": "q-spacex-starship",
        "text": "Will SpaceX fly Starship to orbit before 31 Jan 2027?",
        "category": "milestone",
        "resolution_sources": ["spacex.com launches", "FAA launch log"],
        "resolution": {"kind": "manual", "sources": ["spacex.com launches", "FAA launch log"]},
        "resolves_at": "2027-01-31",
        "base_rate": 0.60,
    },
    {
        "id": "q-ai-agent-bounty",
        "text": "Will an AI agent win a public bug bounty >$10k before 31 Jan 2027?",
        "category": "AI/teknologi",
        "resolution_sources": ["public bounty disclosures"],
        "resolution": {"kind": "manual", "sources": ["public bounty disclosures", "hackerone.com / bugcrowd.com disclosures"]},
        "resolves_at": "2027-01-31",
        "base_rate": 0.35,
    },
    {
        "id": "q-sol-100",
        "text": "Will SOL close December 2026 above $100?",
        "category": "crypto",
        "resolution_sources": ["Binance SOL/USDT monthly close"],
        "resolution": {"kind": "binance_close", "symbol": "SOLUSDT", "interval": "1M", "threshold": 100},
        "resolves_at": "2026-12-31",
        "base_rate": 0.35,
    },
    {
        "id": "q-gold-4500",
        "text": "Will gold close 2026 above $4,500/oz?",
        "category": "makro",
        "resolution_sources": ["Binance PAXG/USDT monthly close", "LBMA gold price"],
        "resolution": {"kind": "binance_close", "symbol": "PAXGUSDT", "interval": "1M", "threshold": 4500},
        "resolves_at": "2026-12-31",
        "base_rate": 0.55,
    },
    {
        "id": "q-doge-050",
        "text": "Will DOGE close January 2027 above $0.50?",
        "category": "crypto",
        "resolution_sources": ["Binance DOGE/USDT monthly close"],
        "resolution": {"kind": "binance_close", "symbol": "DOGEUSDT", "interval": "1M", "threshold": 0.5},
        "resolves_at": "2027-01-31",
        "base_rate": 0.25,
    },
    {
        "id": "q-us-unemp-40",
        "text": "Will the US unemployment rate fall below 4.0% in January 2027?",
        "category": "makro",
        "resolution_sources": ["BLS Employment Situation", "FRED (UNRATE)"],
        "resolution": {"kind": "manual", "sources": ["bls.gov Employment Situation", "FRED (UNRATE)"]},
        "resolves_at": "2027-02-05",
        "base_rate": 0.45,
    },
    {
        "id": "q-nvidia-70b",
        "text": "Will NVIDIA report quarterly revenue above $70B in its next earnings?",
        "category": "AI/teknologi",
        "resolution_sources": ["NVIDIA investor relations", "SEC 10-Q filing"],
        "resolution": {"kind": "manual", "sources": ["nvidia.com investor relations", "SEC EDGAR 10-Q"]},
        "resolves_at": "2027-02-28",
        "base_rate": 0.50,
    },
]

# Mock outcomes for the local demo only (question_id -> 0/1).
MOCK_OUTCOMES = {
    "q-fed-jan27": 1,
    "q-btc-45k": 0,
    "q-eth-1500": 0,
    "q-spacex-starship": 1,
    "q-ai-agent-bounty": 0,
    "q-sol-100": 0,
    "q-gold-4500": 1,
    "q-doge-050": 0,
    "q-us-unemp-40": 1,
    "q-nvidia-70b": 1,
}


def get_question(question_id: str) -> dict:
    for q in QUESTIONS:
        if q["id"] == question_id:
            return q
    raise KeyError(f"unknown question {question_id}")
