"""TaoCast validator (v0): issues questions, collects forecasts, scores.

Flow per question:
  1. POST /forecast (hotkey-signed) to every registered miner.
  2. Consensus = median of the forecasts.
  3. On resolution, score each miner (Brier + calibration + uniqueness)
     and print the leaderboard + the u16 Yuma weights it would set.

On-chain weight-setting lands in week 2-3 (needs a live subnet + stake);
``--set-weights`` currently prints the weights instead of submitting them.
Use ``--mock-resolve`` for the local demo (resolutions from questions.py).
"""

from __future__ import annotations

import argparse
import json
import urllib.request

from . import auth, scoring
from .questions import MOCK_OUTCOMES, QUESTIONS


class Validator:
    def __init__(self, wallet, miners: list[dict]):
        """miners: [{hotkey, url}] — url like http://127.0.0.1:8091"""
        self.wallet = wallet
        self.miners = miners
        self.history: dict[str, list[tuple[float, int]]] = {m["hotkey"]: [] for m in miners}

    def collect(self, question: dict) -> list[dict]:
        body = json.dumps({"question_id": question["id"]}).encode()
        out = []
        for miner in self.miners:
            headers = auth.sign_request(
                self.wallet, method="POST", path="/forecast", body=body,
                receiver_ss58=miner["hotkey"],
            )
            req = urllib.request.Request(miner["url"] + "/forecast", data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read())
                fc = data["forecast"]
                fc["miner"] = miner["hotkey"]
                out.append(fc)
            except Exception as exc:  # noqa: BLE001 - one dead miner must not kill the round
                print(f"  miner {miner['hotkey'][:12]}... unreachable: {exc}")
        return out

    def score_round(self, question: dict, forecasts: list[dict], outcome: int) -> list[dict]:
        consensus = scoring.consensus_probability([f["p"] for f in forecasts])
        rows = []
        for fc in forecasts:
            detail = scoring.composite_score(
                fc["p"], outcome, consensus, self.history[fc["miner"]],
            )
            self.history[fc["miner"]].append((fc["p"], outcome))
            rows.append({"miner": fc["miner"], "p": fc["p"], "consensus": consensus, **detail})
        return sorted(rows, key=lambda r: r["composite"], reverse=True)

    def weights(self, rows: list[dict]) -> dict[str, int]:
        return scoring.to_yuma_weights({r["miner"]: r["composite"] for r in rows})


def main() -> None:
    parser = argparse.ArgumentParser(description="TaoCast validator (v0)")
    parser.add_argument("--wallet", default="taocast")
    parser.add_argument("--hotkey", default="validator")
    parser.add_argument("--miners", default="miners.json",
                        help="JSON list of {hotkey, url}")
    parser.add_argument("--mock-resolve", action="store_true",
                        help="resolve with mock outcomes (local demo)")
    parser.add_argument("--set-weights", action="store_true",
                        help="set weights on-chain (NOT YET IMPLEMENTED)")
    args = parser.parse_args()

    if args.set_weights:
        raise NotImplementedError(
            "on-chain weight setting needs a live subnet + stake (week 2-3); "
            "run without --set-weights to print the weights instead."
        )
    wallet = auth.load_wallet(args.wallet, args.hotkey)
    with open(args.miners) as fh:
        miners = json.load(fh)
    validator = Validator(wallet, miners)

    for question in QUESTIONS:
        print(f"\n== {question['id']}: {question['text']}")
        forecasts = validator.collect(question)
        if not forecasts:
            print("  no forecasts collected")
            continue
        outcome = MOCK_OUTCOMES.get(question["id"]) if args.mock_resolve else None
        if outcome is None:
            print(f"  collected {len(forecasts)} forecasts (unresolved, no scoring yet)")
            for fc in forecasts:
                print(f"    {fc['miner'][:12]}... p={fc['p']}")
            continue
        rows = validator.score_round(question, forecasts, outcome)
        for r in rows:
            print(f"  {r['miner'][:12]}... p={r['p']:.3f} consensus={r['consensus']:.3f} "
                  f"composite={r['composite']:.3f} (brier {r['brier_reward']:.3f}, "
                  f"calib {r['calibration_reward']:.3f}, uniq {r['uniqueness_bonus']:.3f})")
        print("  outcome:", outcome, "| Yuma weights:", validator.weights(rows))


if __name__ == "__main__":
    main()
