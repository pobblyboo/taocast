"""TaoCast miner (v0.2.0): plain HTTP server, hotkey-authenticated.

Endpoints (all POST, btauth/1 signed):

- ``/forecast`` — DEPRECATED legacy endpoint (v0 heuristic API shape).
  Still served for backwards compatibility; returns the ensemble forecast.
- ``/commit`` — ``{question_id, commitment?}``. Stores the miner's
  commitment for a question. If ``commitment`` is omitted the miner
  generates its forecast and commitment itself and returns it.
- ``/reveal`` — ``{question_id, p, salt, confidence, rationale, model}``.
  The reveal is checked against the stored commitment; a reveal without
  a prior commit, or whose hash does not match, is rejected (400).

Forecasts come from the EnsembleModel (base rate + Binance momentum,
per-hotkey blend) — no more v0 heuristic offset.

Run:
    python -m taocast.miner --wallet taocast --hotkey miner1 --port 8091
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, commit_reveal
from .models import EnsembleModel
from .questions import get_question


def forecast(wallet, question: dict) -> dict:
    """Ensemble forecast for a question (base rate + momentum, per-hotkey)."""
    result = EnsembleModel().forecast(question, wallet.hotkey.ss58_address)
    return {
        "question_id": question["id"],
        "p": result["p"],
        "confidence": result["confidence"],
        "rationale": result["rationale"],
        "model": result["model"],
        "hotkey": wallet.hotkey.ss58_address,
    }


def make_handler(wallet, trusted: dict[str, int]):
    # Per-process commit store: question_id -> {"commitment", "salt", "forecast"}
    commits: dict[str, dict] = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep stdout clean
            pass

        def _send(self, code: int, obj: dict):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _auth(self, body: bytes):
            return auth.verify_request(
                dict(self.headers), body, method="POST", path=self.path,
                self_hotkey_ss58=wallet.hotkey.ss58_address,
            )

        def _read_body(self) -> bytes:
            n = int(self.headers.get("Content-Length", 0))
            return self.rfile.read(n)

        def do_POST(self):
            if self.path == "/forecast":
                return self._handle_forecast()
            if self.path == "/commit":
                return self._handle_commit()
            if self.path == "/reveal":
                return self._handle_reveal()
            return self._send(404, {"ok": False, "error": "unknown path"})

        def _handle_forecast(self):
            """DEPRECATED (v0 API shape). Use /commit + /reveal instead."""
            body = self._read_body()
            try:
                caller = self._auth(body)
            except Exception as exc:  # noqa: BLE001 - auth failure -> 401
                return self._send(401, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            try:
                req = json.loads(body)
                question = get_question(req["question_id"])
            except (KeyError, ValueError, json.JSONDecodeError) as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            result = forecast(wallet, question)
            result["caller"] = caller.hotkey_ss58
            return self._send(200, {"ok": True, "forecast": result, "deprecated": True})

        def _handle_commit(self):
            body = self._read_body()
            try:
                caller = self._auth(body)
            except Exception as exc:  # noqa: BLE001 - auth failure -> 401
                return self._send(401, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            try:
                req = json.loads(body)
                question = get_question(req["question_id"])
            except (KeyError, ValueError, json.JSONDecodeError) as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            hotkey = wallet.hotkey.ss58_address
            if req.get("commitment"):
                commitment = req["commitment"]
                commits[question["id"]] = {"commitment": commitment, "salt": None, "forecast": None}
            else:
                fc = forecast(wallet, question)
                commitment, salt = commit_reveal.new_commit(question["id"], fc["p"], hotkey)
                commits[question["id"]] = {"commitment": commitment, "salt": salt, "forecast": fc}
            return self._send(200, {
                "ok": True, "question_id": question["id"], "commitment": commitment,
                "hotkey": hotkey, "caller": caller.hotkey_ss58,
            })

        def _handle_reveal(self):
            """Two modes:
            - ``{question_id}`` only: the miner reveals its own stored
              forecast + salt (generated at /commit time). The validator
              verifies the hash itself.
            - ``{question_id, p, salt, ...}``: an externally supplied
              reveal, checked against the stored commitment (400 on
              missing commit or hash mismatch).
            """
            body = self._read_body()
            try:
                caller = self._auth(body)
            except Exception as exc:  # noqa: BLE001 - auth failure -> 401
                return self._send(401, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            try:
                req = json.loads(body)
                question = get_question(req["question_id"])
            except (KeyError, ValueError, json.JSONDecodeError) as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            stored = commits.get(question["id"])
            if stored is None:
                return self._send(400, {"ok": False, "error": "no commitment stored for this question"})
            hotkey = wallet.hotkey.ss58_address
            if "p" not in req or "salt" not in req:
                # Miner-side reveal of its own stored forecast.
                if stored.get("forecast") is None or stored.get("salt") is None:
                    return self._send(400, {"ok": False, "error": "reveal needs p and salt (commitment was supplied externally)"})
                fc = dict(stored["forecast"])
                fc["salt"] = stored["salt"]
                fc["commitment"] = stored["commitment"]
                fc["caller"] = caller.hotkey_ss58
                fc["verified"] = commit_reveal.verify_reveal(
                    question["id"], fc["p"], stored["salt"], hotkey, stored["commitment"])
                return self._send(200, {"ok": True, "forecast": fc})
            try:
                p = float(req["p"])
                salt = str(req["salt"])
            except (ValueError, TypeError) as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            if not commit_reveal.verify_reveal(question["id"], p, salt, hotkey, stored["commitment"]):
                return self._send(400, {"ok": False, "error": "reveal does not match stored commitment"})
            result = {
                "question_id": question["id"],
                "p": round(p, 4),
                "confidence": req.get("confidence", 0.7),
                "rationale": req.get("rationale", ""),
                "model": req.get("model", "unknown"),
                "hotkey": hotkey,
                "caller": caller.hotkey_ss58,
                "verified": True,
            }
            return self._send(200, {"ok": True, "forecast": result})

    return Handler


def serve(wallet_name: str, hotkey_name: str, port: int, trusted: dict[str, int]):
    wallet = auth.load_wallet(wallet_name, hotkey_name)
    auth.configure_trusted_receiver(wallet.hotkey.ss58_address, trusted)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(wallet, trusted))
    print(f"miner {hotkey_name} listening on 127.0.0.1:{port} (hotkey {wallet.hotkey.ss58_address[:12]}...)")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="TaoCast miner (v0.2.0)")
    parser.add_argument("--wallet", default="taocast")
    parser.add_argument("--hotkey", default="miner1")
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--trust", nargs="*", default=[],
                        help="validator hotkey SS58s to trust (default: trust any caller is OFF)")
    args = parser.parse_args()
    trusted = {ss58: auth.SR25519 for ss58 in args.trust}
    serve(args.wallet, args.hotkey, args.port, trusted)


if __name__ == "__main__":
    main()
