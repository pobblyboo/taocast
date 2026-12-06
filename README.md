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

## Status (week 1 — feasibility, 6 Dec 2026)

- ✅ Bittensor 11.3.8 connects to testnet from this VM (block ~8,598,5xx)
- ✅ Hotkey-signed HTTP round-trip verified (tampered request -> 401)
- ✅ Subnet registration cost on testnet: **τ1.0** (live chain read)
- ✅ Testnet has 675 subnets (netuids 0–674)
- ⏳ **Test TAO not yet funded** (coldkey balance τ0): Taoswap open faucet
  needs a Turnstile solve in a browser (1 τ/day); wallet mode needs 0.1
  mainnet TAO (not available); Discord `#testnet-faucet` is the fallback.
  Registration needs ~τ1 + a small carrier fee, so the plan is 2 daily
  claims or one Discord grant.
- ⚠️ This VM has no public IP (CGNAT) and no Docker, so miners/validator
  run on one host (127.0.0.1) and the dev loop runs against live testnet,
  not a localnet. The subnet itself is still registered live on testnet.

## Roadmap

- **Week 1 (8–14 Dec)**: feasibility (done, see above) + **subnet registration**
  once test TAO lands (target 14 Dec — new subnets take ~1 week to activate).
- **Week 2–3 (15–28 Dec)**: real forecasting models, question bank +
  resolution oracles, on-chain weight setting, dashboard.
- **Week 4 (29 Dec–5 Jan)**: 1 validator + 3 miners live on testnet, live
  forecast/score history for the demo.
- **Week 5 (6–10 Jan)**: demo video, pitch, docs, submit (buffer 2 days).

## Testnet only

Everything here targets the **Bittensor testnet**. No mainnet TAO, no real
funds, no payments. Wallet files live in `~/.bittensor/wallets/` and are
never committed (see `.gitignore`).
