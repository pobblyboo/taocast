"""TaoCast miner (v0): plain HTTP server, hotkey-authenticated.

Serves POST /forecast: the validator sends a question, the miner returns
a probabilistic forecast. v0 uses a deterministic heuristic (question base
rate + stable per-hotkey offset); real forecasting models land in week 2-3.

Run:
    python -m taocast.miner --wallet taocast --hotkey miner1 --port 8091
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth
from .questions import get_question
from .scoring import deterministic_offset


def forecast(wallet, question: dict) -> dict:
    """v0 heuristic forecast: base rate + per-miner offset, clipped."""
    p = question["base_rate"] + deterministic_offset(wallet.hotkey.ss58_address, question["id"])
    p = min(max(p, 0.02), 0.98)
    return {
        "question_id": question["id"],
        "p": round(p, 4),
        "confidence": 0.7,
        "rationale": "v0 heuristic: base rate + stable per-miner offset",
        "hotkey": wallet.hotkey.ss58_address,
    }


def make_handler(wallet, trusted: dict[str, int]):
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

        def do_POST(self):
            if self.path != "/forecast":
                return self._send(404, {"ok": False, "error": "unknown path"})
            n = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(n)
            try:
                caller = auth.verify_request(
                    dict(self.headers), body, method="POST", path="/forecast",
                    self_hotkey_ss58=wallet.hotkey.ss58_address,
                )
            except Exception as exc:  # noqa: BLE001 - auth failure -> 401
                return self._send(401, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            try:
                req = json.loads(body)
                question = get_question(req["question_id"])
            except (KeyError, ValueError, json.JSONDecodeError) as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            result = forecast(wallet, question)
            result["caller"] = caller.hotkey_ss58
            return self._send(200, {"ok": True, "forecast": result})

    return Handler


def serve(wallet_name: str, hotkey_name: str, port: int, trusted: dict[str, int]):
    wallet = auth.load_wallet(wallet_name, hotkey_name)
    auth.configure_trusted_receiver(wallet.hotkey.ss58_address, trusted)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(wallet, trusted))
    print(f"miner {hotkey_name} listening on 127.0.0.1:{port} (hotkey {wallet.hotkey.ss58_address[:12]}...)")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="TaoCast miner (v0)")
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
