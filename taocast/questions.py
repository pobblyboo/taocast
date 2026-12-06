"""TaoCast question bank (v0 demo).

Each question has a public resolution source and a base rate the v0
heuristic miner starts from. Real questions are issued by the validator
with a deadline; resolution reads >= 2 independent public sources.
"""

from __future__ import annotations

QUESTIONS = [
    {
        "id": "q-fed-jan27",
        "text": "Will the Fed cut rates at its January 2027 meeting?",
        "resolution_sources": ["federalreserve.gov", "FRED (FEDFUNDS)"],
        "resolves_at": "2027-01-27",
        "base_rate": 0.55,
    },
    {
        "id": "q-btc-45k",
        "text": "Will BTC close the week above $45,000?",
        "resolution_sources": ["Binance BTC/USDT weekly close"],
        "resolves_at": "2026-12-13",
        "base_rate": 0.45,
    },
    {
        "id": "q-eth-1500",
        "text": "Will ETH close December 2026 above $1,500?",
        "resolution_sources": ["Binance ETH/USDT monthly close"],
        "resolves_at": "2026-12-31",
        "base_rate": 0.40,
    },
    {
        "id": "q-spacex-starship",
        "text": "Will SpaceX fly Starship to orbit before 31 Jan 2027?",
        "resolution_sources": ["spacex.com launches", "FAA launch log"],
        "resolves_at": "2027-01-31",
        "base_rate": 0.60,
    },
    {
        "id": "q-ai-agent-bounty",
        "text": "Will an AI agent win a public bug bounty >$10k before 31 Jan 2027?",
        "resolution_sources": ["public bounty disclosures"],
        "resolves_at": "2027-01-31",
        "base_rate": 0.35,
    },
]

# Mock outcomes for the local demo only (question_id -> 0/1).
MOCK_OUTCOMES = {
    "q-fed-jan27": 1,
    "q-btc-45k": 0,
    "q-eth-1500": 0,
    "q-spacex-starship": 1,
    "q-ai-agent-bounty": 0,
}


def get_question(question_id: str) -> dict:
    for q in QUESTIONS:
        if q["id"] == question_id:
            return q
    raise KeyError(f"unknown question {question_id}")
