"""TaoCast scoring: Brier + calibration + anti-herd uniqueness.

Every component is in [0, 1], higher is better. Per resolved forecast::

    score = 0.5 * brier_reward + 0.3 * calibration_reward + 0.2 * uniqueness_bonus

- ``brier_reward``: 1 - (p - outcome)^2. Rewards accurate probabilities.
- ``calibration_reward``: 1 - ECE over the miner's resolved history. Rewards
  honest probabilities (a claimed 70% should happen ~70% of the time).
  Miners with fewer than 5 resolved forecasts get a neutral 0.5.
- ``uniqueness_bonus``: |p - consensus| * (1 - brier), but only when the
  forecast is on the correct side of 0.5 — a wrong contrarian gets 0.

Weights are the composite scores normalised to u16 Yuma weights (sum 65535).
"""

from __future__ import annotations

import hashlib
import math

W_BRIER = 0.5
W_CALIBRATION = 0.3
W_UNIQUENESS = 0.2
MIN_HISTORY_FOR_CALIBRATION = 5
N_BUCKETS = 10


def brier_score(p: float, outcome: int) -> float:
    """Squared error of a probabilistic forecast. Lower is better."""
    if not 0.0 <= p <= 1.0:
        raise ValueError(f"p must be in [0, 1], got {p}")
    if outcome not in (0, 1):
        raise ValueError(f"outcome must be 0 or 1, got {outcome}")
    return (p - outcome) ** 2


def brier_reward(p: float, outcome: int) -> float:
    """Accuracy reward in [0, 1]."""
    return 1.0 - brier_score(p, outcome)


def expected_calibration_error(pairs: list[tuple[float, int]]) -> float:
    """ECE over 10 confidence buckets. Lower is better, in [0, 1]."""
    if not pairs:
        return 0.0
    buckets: dict[int, list[int]] = {}
    for p, outcome in pairs:
        idx = min(int(p * N_BUCKETS), N_BUCKETS - 1)
        buckets.setdefault(idx, []).append(outcome)
    ece = 0.0
    for idx, outcomes in buckets.items():
        avg_p = sum(p for p, _ in pairs if min(int(p * N_BUCKETS), N_BUCKETS - 1) == idx) / len(outcomes)
        frac_pos = sum(outcomes) / len(outcomes)
        ece += abs(avg_p - frac_pos) * (len(outcomes) / len(pairs))
    return min(max(ece, 0.0), 1.0)


def calibration_reward(history: list[tuple[float, int]]) -> float:
    """Calibration reward in [0, 1]; neutral 0.5 while history is too short."""
    if len(history) < MIN_HISTORY_FOR_CALIBRATION:
        return 0.5
    return 1.0 - expected_calibration_error(history)


def uniqueness_bonus(p: float, consensus_p: float, outcome: int) -> float:
    """Reward for being accurate AND different from the consensus.

    Only forecasts on the correct side of 0.5 earn anything; a wrong
    contrarian gets exactly 0 (being different is not enough).
    """
    correct_side = (p > 0.5 and outcome == 1) or (p < 0.5 and outcome == 0)
    if not correct_side:
        return 0.0
    return abs(p - consensus_p) * (1.0 - brier_score(p, outcome))


def composite_score(
    p: float,
    outcome: int,
    consensus_p: float,
    history: list[tuple[float, int]],
) -> dict[str, float]:
    """Full component breakdown + composite for one resolved forecast."""
    br = brier_reward(p, outcome)
    cr = calibration_reward(history)
    ub = uniqueness_bonus(p, consensus_p, outcome)
    composite = W_BRIER * br + W_CALIBRATION * cr + W_UNIQUENESS * ub
    return {
        "brier_reward": br,
        "calibration_reward": cr,
        "uniqueness_bonus": ub,
        "composite": min(max(composite, 0.0), 1.0),
    }


def consensus_probability(forecasts: list[float]) -> float:
    """Median of miners' probabilities (robust to outliers)."""
    if not forecasts:
        raise ValueError("no forecasts")
    ordered = sorted(forecasts)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def to_yuma_weights(scores: dict[str, float]) -> dict[str, int]:
    """Normalise composite scores to u16 Yuma weights summing to 65535.

    All-zero scores split evenly (no miner is punished for a cold start).
    """
    if not scores:
        return {}
    total = sum(max(s, 0.0) for s in scores.values())
    if total <= 0:
        n = len(scores)
        base, rem = divmod(65535, n)
        return {k: base + (1 if i < rem else 0) for i, k in enumerate(scores)}
    raw = {k: max(s, 0.0) / total * 65535 for k, s in scores.items()}
    weights = {k: int(math.floor(v)) for k, v in raw.items()}
    # Distribute the rounding remainder to the largest fractional parts.
    remainder = 65535 - sum(weights.values())
    for k in sorted(raw, key=lambda k: raw[k] - weights[k], reverse=True)[:remainder]:
        weights[k] += 1
    return weights


def deterministic_offset(hotkey_ss58: str, question_id: str, span: float = 0.08) -> float:
    """Stable per-(miner, question) offset in [-span, +span].

    Used by the v0 heuristic miner so different miners disagree honestly
    instead of all returning the same base rate.
    """
    digest = hashlib.sha256(f"{hotkey_ss58}:{question_id}".encode()).digest()
    frac = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF
    return (frac * 2 - 1) * span
