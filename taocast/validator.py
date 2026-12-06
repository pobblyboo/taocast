"""TaoCast validator (v0.2.0): commit-reveal rounds, scoring, on-chain weights.

Flow per question:
  1. POST /commit (hotkey-signed) to every miner — each miner returns a
     sha256 commitment to its forecast (nobody can copy the consensus).
  2. POST /reveal — each miner reveals p + salt; the validator verifies
     the hash against the stored commitment. Only verified reveals are
     scored; unverified / missing reveals earn nothing.
  3. Resolution: ``--mock-resolve`` (local demo) or the live oracle
     (Binance close for price questions, operator evidence for manual ones).
  4. Score each miner (Brier + calibration + uniqueness) and aggregate
     the leaderboard + the u16 Yuma weights.

``--set-weights`` submits the weights on-chain via ``bt.set_weights``
(testnet, netuid 675). It needs each miner's uid — from ``miners.json``
(``uid`` field) or a live metagraph read; with no registered miners it
prints a warning and continues without submitting.

``--out results.json`` writes the round results; ``--dashboard`` also
writes a static HTML dashboard from them.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import urllib.request
from datetime import datetime, timezone

import bittensor as bt

from . import auth, commit_reveal, dashboard, oracle, scoring
from .questions import MOCK_OUTCOMES, QUESTIONS

NETUID = 675
NETWORK = "test"


class Validator:
    def __init__(self, wallet, miners: list[dict]):
        """miners: [{hotkey, url, uid?}] — url like http://127.0.0.1:8091"""
        self.wallet = wallet
        self.miners = miners
        self.history: dict[str, list[tuple[float, int]]] = {m["hotkey"]: [] for m in miners}

    def _post(self, miner: dict, path: str, body: dict) -> dict:
        data = json.dumps(body).encode()
        headers = auth.sign_request(
            self.wallet, method="POST", path=path, body=data,
            receiver_ss58=miner["hotkey"],
        )
        req = urllib.request.Request(miner["url"] + path, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())

    def collect_commits(self, question: dict) -> dict[str, str]:
        """Phase 1: gather one commitment per miner. Returns {hotkey: commitment}."""
        commits = {}
        for miner in self.miners:
            try:
                data = self._post(miner, "/commit", {"question_id": question["id"]})
                commits[miner["hotkey"]] = data["commitment"]
                print(f"  commit {miner['hotkey'][:12]}... {data['commitment'][:16]}…")
            except Exception as exc:  # noqa: BLE001 - one dead miner must not kill the round
                print(f"  miner {miner['hotkey'][:12]}... commit failed: {exc}")
        return commits

    def collect_reveals(self, question: dict, commits: dict[str, str]) -> list[dict]:
        """Phase 2: gather reveals, verify each against its commitment."""
        out = []
        for miner in self.miners:
            hotkey = miner["hotkey"]
            if hotkey not in commits:
                continue
            try:
                data = self._post(miner, "/reveal", {"question_id": question["id"]})
                fc = data["forecast"]
                ok = commit_reveal.verify_reveal(
                    question["id"], fc["p"], fc["salt"], hotkey, commits[hotkey])
                if not ok:
                    print(f"  miner {hotkey[:12]}... reveal FAILED verification, skipped")
                    continue
                fc["miner"] = hotkey
                fc["verified"] = True
                out.append(fc)
            except Exception as exc:  # noqa: BLE001 - one dead miner must not kill the round
                print(f"  miner {hotkey[:12]}... reveal failed: {exc}")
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


def hotkey_to_uid_map(miners: list[dict]) -> dict[str, int]:
    """Map miner hotkeys to chain uids.

    Prefers the ``uid`` field in miners.json; fills gaps from a live
    metagraph read. Returns {} when nothing can be resolved.
    """
    mapping = {m["hotkey"]: m["uid"] for m in miners if "uid" in m}
    missing = [m["hotkey"] for m in miners if "hotkey" not in mapping]
    if not missing:
        return mapping
    try:
        from bittensor import metagraph as mg

        async def _fetch():
            async with bt.Client(network=NETWORK) as client:
                return await mg.fetch(client, NETUID, commitments=False)

        graph = asyncio.run(_fetch())
        if graph is not None:
            for neuron in graph.neurons:
                if neuron.hotkey in missing:
                    mapping[neuron.hotkey] = neuron.uid
    except Exception as exc:  # noqa: BLE001 - metagraph read is best-effort
        print(f"  warning: metagraph read failed ({exc}); uids only from miners.json")
    return mapping


def aggregate_leaderboard(rounds: list[dict]) -> list[dict]:
    """Mean component scores per miner across all scored rounds."""
    agg: dict[str, dict] = {}
    for rnd in rounds:
        for row in rnd.get("rows", []):
            a = agg.setdefault(row["miner"], {"composite": [], "brier_reward": [],
                                              "calibration_reward": [], "uniqueness_bonus": []})
            for k in a:
                a[k].append(row[k])
    out = []
    for miner, vals in agg.items():
        out.append({
            "miner": miner,
            "composite": sum(vals["composite"]) / len(vals["composite"]),
            "brier_reward": sum(vals["brier_reward"]) / len(vals["brier_reward"]),
            "calibration_reward": sum(vals["calibration_reward"]) / len(vals["calibration_reward"]),
            "uniqueness_bonus": sum(vals["uniqueness_bonus"]) / len(vals["uniqueness_bonus"]),
            "forecasts": len(vals["composite"]),
        })
    return sorted(out, key=lambda r: r["composite"], reverse=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="TaoCast validator (v0.2.0)")
    parser.add_argument("--wallet", default="taocast")
    parser.add_argument("--hotkey", default="validator")
    parser.add_argument("--miners", default="miners.json",
                        help="JSON list of {hotkey, url, uid?}")
    parser.add_argument("--mock-resolve", action="store_true",
                        help="resolve with mock outcomes (local demo)")
    parser.add_argument("--set-weights", action="store_true",
                        help="submit weights on-chain (testnet netuid 675)")
    parser.add_argument("--out", default=None, help="write round results to this JSON file")
    parser.add_argument("--dashboard", default=None, help="also write a static HTML dashboard here")
    parser.add_argument("--questions", nargs="*", default=None,
                        help="question ids to run (default: all)")
    args = parser.parse_args()

    wallet = auth.load_wallet(args.wallet, args.hotkey)
    with open(args.miners) as fh:
        miners = json.load(fh)
    validator = Validator(wallet, miners)

    selected = [q for q in QUESTIONS if args.questions is None or q["id"] in args.questions]
    rounds: list[dict] = []
    for question in selected:
        print(f"\n== {question['id']}: {question['text']}")
        commits = validator.collect_commits(question)
        forecasts = validator.collect_reveals(question, commits)
        if not forecasts:
            print("  no verified forecasts collected")
            rounds.append({"question_id": question["id"], "question_text": question["text"],
                           "category": question.get("category", ""), "outcome": None,
                           "consensus": None, "forecasts": [], "rows": []})
            continue
        if args.mock_resolve:
            outcome = MOCK_OUTCOMES.get(question["id"])
            evidence = ["mock outcome (local demo)"]
        else:
            res = oracle.resolve(question)
            outcome = res.outcome
            evidence = res.evidence
        if outcome is None:
            print(f"  collected {len(forecasts)} verified forecasts (unresolved, no scoring yet)")
            for fc in forecasts:
                print(f"    {fc['miner'][:12]}... p={fc['p']}")
            print(f"  resolution: {'; '.join(evidence)}")
            rounds.append({"question_id": question["id"], "question_text": question["text"],
                           "category": question.get("category", ""), "outcome": None,
                           "consensus": scoring.consensus_probability([f["p"] for f in forecasts]),
                           "forecasts": forecasts, "rows": []})
            continue
        rows = validator.score_round(question, forecasts, outcome)
        for r in rows:
            print(f"  {r['miner'][:12]}... p={r['p']:.3f} consensus={r['consensus']:.3f} "
                  f"composite={r['composite']:.3f} (brier {r['brier_reward']:.3f}, "
                  f"calib {r['calibration_reward']:.3f}, uniq {r['uniqueness_bonus']:.3f})")
        print("  outcome:", outcome, "| evidence:", "; ".join(evidence))
        print("  Yuma weights:", validator.weights(rows))
        rounds.append({"question_id": question["id"], "question_text": question["text"],
                       "category": question.get("category", ""), "outcome": outcome,
                       "consensus": rows[0]["consensus"] if rows else None,
                       "forecasts": forecasts, "rows": rows})

    leaderboard = aggregate_leaderboard(rounds)
    weights = scoring.to_yuma_weights({r["miner"]: r["composite"] for r in leaderboard})
    results = {
        "title": "TaoCast round — netuid 675 (testnet)",
        "netuid": NETUID,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "questions_resolved": sum(1 for r in rounds if r["outcome"] is not None),
        "rounds": rounds,
        "leaderboard": leaderboard,
        "weights": weights,
    }

    if args.set_weights:
        uid_map = hotkey_to_uid_map(miners)
        onchain = {uid_map[r["miner"]]: r["composite"] for r in leaderboard if r["miner"] in uid_map}
        if not onchain:
            print("\nWARNING: no miner hotkey maps to a registered uid on netuid 675 — "
                  "weights NOT submitted on-chain.")
        else:
            print(f"\nSubmitting weights on-chain (netuid {NETUID}, {NETWORK}): {onchain}")
            try:
                result = bt.set_weights(
                    NETUID, onchain, wallet="taocast", hotkey="validator", network=NETWORK)
                print("  set_weights OK:", result)
                results["onchain"] = {"uids": onchain, "result": str(result)}
            except Exception as exc:  # noqa: BLE001 - report the chain error, don't crash
                print(f"  set_weights FAILED: {type(exc).__name__}: {exc}")
                results["onchain"] = {"uids": onchain, "error": f"{type(exc).__name__}: {exc}"}

    if args.out:
        with open(args.out, "w") as fh:
            json.dump(results, fh, indent=2)
        print(f"\nresults written to {args.out}")

    if args.dashboard:
        if not args.out:
            tmp = args.dashboard + ".results.json"
            with open(tmp, "w") as fh:
                json.dump(results, fh, indent=2)
            dashboard.generate(tmp, args.dashboard)
        else:
            dashboard.generate(args.out, args.dashboard)
        print(f"dashboard written to {args.dashboard}")


if __name__ == "__main__":
    main()
