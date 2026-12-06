"""Local demo: 3 miners + 1 validator on localhost, mock resolutions.

Runs the full TaoCast loop end to end with real hotkey-signed HTTP auth
and the commit-reveal protocol:
  python scripts/local_demo.py

No chain access needed (weights are printed, not submitted).
Writes results.json + dashboard.html to demo-output/ in the repo root.
"""

import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from taocast import auth  # noqa: E402

MINERS = [
    ("miner1", 8091),
    ("miner2", 8092),
    ("miner3", 8093),
]
VALIDATOR_HOTKEY = "validator"


def main() -> None:
    repo_root = os.path.join(os.path.dirname(__file__), "..")
    out_dir = os.path.join(repo_root, "demo-output")
    os.makedirs(out_dir, exist_ok=True)
    results_path = os.path.join(out_dir, "results.json")
    dashboard_path = os.path.join(out_dir, "dashboard.html")

    validator = auth.load_wallet("taocast", VALIDATOR_HOTKEY)
    miners_cfg = []
    procs = []
    for hotkey, port in MINERS:
        wallet = auth.load_wallet("taocast", hotkey)
        miners_cfg.append({"hotkey": wallet.hotkey.ss58_address, "url": f"http://127.0.0.1:{port}"})
        procs.append(subprocess.Popen(
            [sys.executable, "-m", "taocast.miner", "--wallet", "taocast",
             "--hotkey", hotkey, "--port", str(port),
             "--trust", validator.hotkey.ss58_address],
            cwd=repo_root,
        ))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(miners_cfg, fh)
        miners_file = fh.name
    time.sleep(3)  # let miners bind
    try:
        result = subprocess.run(
            [sys.executable, "-m", "taocast.validator", "--wallet", "taocast",
             "--hotkey", VALIDATOR_HOTKEY, "--miners", miners_file, "--mock-resolve",
             "--out", results_path, "--dashboard", dashboard_path],
            cwd=repo_root,
            capture_output=False,
        )
        print("\nvalidator exit code:", result.returncode)
        print("results:", results_path)
        print("dashboard:", dashboard_path)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            p.wait(timeout=5)
        os.unlink(miners_file)


if __name__ == "__main__":
    main()
