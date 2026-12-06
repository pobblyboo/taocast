# TaoCast — Decentralised Event Forecasting on Bittensor

**Track 1 — Build a Subnet · Bittensor Global Hackathon 2026**

Prediction markets move billions, but their forecasts come from one centralised
platform or a handful of analysts. TaoCast is a Bittensor subnet where many
independent forecasters compete and get paid by accuracy — on **real-world
events** (macro, elections, milestones), not asset prices. Existing prediction
subnets (Synth SN50, MANTIS SN123) only forecast prices; TaoCast forecasts
events.

## How it works

1. **Validator** publishes event questions with public resolution sources
   and a deadline (e.g. *"Will the Fed cut rates at its Jan 2027 meeting?"*).
2. **Miners** submit probabilistic forecasts (P + confidence + short rationale)
   **before the deadline, via commit-reveal**, so nobody can copy others.
3. After the event, the validator resolves ground truth from public sources
   (FRED, Binance, official announcements) and scores each miner:
   - **Brier score** — probability accuracy (50% of the score)
   - **Calibration** — does a claimed 70% happen ~70% of the time? (30%)
   - **Uniqueness bonus** — accurate AND different from the consensus pays
     more, which fights herding (20%)
4. Yuma weights are set from the composite scores; a public dashboard shows
   each miner's accuracy, calibration and question history.

Miners are CPU-only: the commodity is the *forecast*, not GPU.

## Incentive design (the product)

- **Anti-herding**: the uniqueness bonus is multiplied by accuracy, so a
  wrong contrarian earns nothing and a right contrarian earns the most.
- **Anti-copying**: commit-reveal before the deadline; late forecasts are
  rejected.
- **Anti-Sybil-split**: one hotkey's forecasts are scored as one identity;
  splitting stake across clones does not multiply the uniqueness bonus.
- **Honest calibration**: overconfident forecasters are punished twice
  (Brier + calibration), so the optimal strategy is to report true beliefs.

## Tech (Bittensor 11)

Bittensor 11 removed the axon/dendrite/synapse stack. TaoCast miners and
validators are **plain HTTP servers**; requests are authenticated with
hotkey signatures (`bittensor.http_auth`, protocol `btauth/1`). Endpoints are
published on-chain with the `ServeAxon` intent. No GPU, no torch needed.

```
validator --(POST /forecast, signed)--> miner --(forecast)--> validator
validator --(scores)--> Yuma weights (on-chain, week 2-3)
```

## Quickstart (local demo, no chain needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# create a testnet wallet (testnet ONLY, never mainnet keys here)
python -c "import bittensor as bt; w = bt.wallet(name='taocast', hotkey='miner1'); w.create_new_coldkey(use_password=False); w.create_new_hotkey(use_password=False)"

# run the full loop: 3 miners + validator, mock resolutions
python scripts/local_demo.py

# unit tests
python -m unittest discover -s tests -v
```

## Status (week 2–3 — build, 6 Dec 2026)

- ✅ Subnet **registered + STARTED on testnet: NetUID 675** (`btcli hparams start`,
  extrinsic 8600175-0008, fee τ0.000172344). Activation delay turned out to
  be **0 blocks** — the ~1-week estimate was wrong; `check-start` showed it
  was startable immediately.
- ✅ **4 neurons**: validator uid 0 + miner1 uid 1, miner2 uid 2, miner3 uid 3
  (burn τ0.0588 / τ0.0735 / τ0.0919). Axons served on-chain for all four
  (ports 8090–8093, blocks 8600217–8600226).
- ✅ **Yuma weights submitted on-chain** via `bt.set_weights` (commit-reveal,
  timelocked): extrinsic 8600232-0006, weights {uid 2: 0.586, uid 3: 0.580,
  uid 1: 0.579}. The commit auto-reveals at drand round 34581962
  (~17:27 WITA 6 Dec); weights appear in `Weights` storage only after that.
- ✅ **v0.2.0 code**: real ensemble forecasting models (base rate + Binance
  momentum), resolution oracle (live Binance closes + manual with ≥2 sources),
  commit-reveal forecast protocol, on-chain weight setting, static HTML
  dashboard. **51/51 unit tests pass**; `python scripts/local_demo.py` runs
  the full loop (10 questions, all reveals verified, weights sum 65535).
- ⚠️ **Disclosures (read before judging the deployment):**
  - This VM has no public IP (CGNAT) and no Docker, so miners/validator run
    on one host. The chain **rejected 127.0.0.1 as an axon IP**, so the
    served axon address is the VM's LAN/CGNAT address `198.19.0.2` — it is
    **not reachable from the public internet**. The subnet is live on testnet
    (NetUID + weights work), but all nodes are on one host.
  - `api.binance.com` is geo-blocked from this VM (HTTP 451), so the
    momentum model falls back to the base rate here; the ensemble still
    differentiates miners via per-hotkey blend weights + conviction. From a
    location with Binance access, momentum activates with no code change.

## Roadmap

- **Week 1 (8–14 Dec)**: feasibility (done, see above) + **subnet registration**
  once test TAO lands (target 14 Dec — new subnets take ~1 week to activate).
  **Done early: registered + activated 6 Dec (NetUID 675, delay was 0).**
- **Week 2–3 (15–28 Dec)**: real forecasting models, question bank +
  resolution oracles, on-chain weight setting, dashboard.
  **Done 6 Dec (v0.2.0): ensemble models, oracle, commit-reveal, on-chain
  weights committed, dashboard, 51/51 tests.**
- **Week 4 (29 Dec–5 Jan)**: 1 validator + 3 miners live on testnet, live
  forecast/score history for the demo. **Neurons + axons already live;
  remaining: keep the loop running and collect real (non-mock) resolutions.**
- **Week 5 (6–10 Jan)**: demo video, pitch, docs, submit (buffer 2 days).

## Testnet only

Everything here targets the **Bittensor testnet**. No mainnet TAO, no real
funds, no payments. Wallet files live in `~/.bittensor/wallets/` and are
never committed (see `.gitignore`).
