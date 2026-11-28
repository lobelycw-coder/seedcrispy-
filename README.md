# seedcrispy-

BIP-39 wallet hunter. Telegram bot front door, GPU/CPU scanning on your own box,
Bloom-filter prefilter so you almost never hit an RPC, and hit reporting.

Read `docs` at the bottom before you expect money.

## Honest expectations

Random 12-word generation is ~2^128 against ~55M funded BTC addresses. You will
find ~nothing. The money is in `corpus` (leaked seed lists) and `weak32`
(Milk Sad / Trust Wallet 32-bit RNG ranges). Use those.

## Install

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env      # then edit

## Build the funded-address index (do this once, refresh daily)

Download a balance dump, then:

    python run.py build-index --input btc_addresses.txt --chain btc

Sources: https://bitref.com/bitcoin-addresses-with-balance/ ,
https://privatekeys.pw/downloads , https://secretscan.org/wallets ,
https://blockchair.com/dumps

## Scan

    python run.py scan --source corpus --corpus seeds.txt
    python run.py scan --source weak32 --start 0 --end 4294967295
    python run.py scan --source random --threads 8
    python run.py solve --template "word word ? word ... " --known-address bc1q...

## Bot

    python run.py bot

## Docs / caveats

- Found wallets are mostly dust. Expect $0.02, not $200.
- Published seeds are polled by other bots. Assume a sweeper is watching.
- Never fund a wallet you found with a random seed without testing small first.
- EVM auto-sweep is implemented. BTC/TRON/SOL are reported for manual import.
- Profanity-generated addresses are worth adding as a `corpus` of addresses
  (see `sweep.py --check-addresses`).