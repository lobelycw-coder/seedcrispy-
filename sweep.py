"""EVM auto-sweep. BTC/TRON/SOL are left to manual import by design."""
from __future__ import annotations

import httpx
from bip_utils import Bip39SeedGenerator
from eth_account import Account

from config import cfg
from core.derive import derive

RPC_FOR = {"eth": cfg.evm_rpc, "bsc": cfg.bsc_rpc, "polygon": cfg.polygon_rpc}


async def _rpc(client: httpx.AsyncClient, url: str, method: str, params: list) -> dict:
    r = await client.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method,
                                     "params": params})
    r.raise_for_status()
    return r.json()


def _raw(signed) -> str:
    raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
    if isinstance(raw, str):
        return raw if raw.startswith("0x") else "0x" + raw
    return "0x" + raw.hex()


async def sweep_evm(mnemonic: str, usd: float) -> str | None:
    if usd < cfg.sweep_min_usd or not cfg.sweep_evm_key:
        return None
    seed = Bip39SeedGenerator(mnemonic).Generate()
    targets = {addr: chain for chain, addr in derive(seed) if chain in RPC_FOR}

    acct = Account.from_key(cfg.sweep_evm_key)
    async with httpx.AsyncClient(timeout=30) as client:
        for addr, chain in targets.items():
            url = RPC_FOR[chain]
            wei = int((await _rpc(client, url, "eth_getBalance", [addr, "latest"]))["result"], 16)
            if wei == 0:
                continue
            gas_price = int((await _rpc(client, url, "eth_gasPrice", []))["result"], 16)
            gas = 21000
            value = wei - gas_price * gas
            if value <= 0:
                continue
            nonce = int((await _rpc(client, url, "eth_getTransactionCount",
                                    [acct.address, "pending"]))["result"], 16)
            chain_id = int((await _rpc(client, url, "eth_chainId", []))["result"], 16)
            signed = acct.sign_transaction({
                "nonce": nonce, "gasPrice": gas_price, "gas": gas,
                "to": acct.address, "value": value, "chainId": chain_id,
            })
            res = await _rpc(client, url, "eth_sendRawTransaction", [_raw(signed)])
            return res.get("result")
    return None
    
    if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from indexer.bloom import open_bloom

    ap = argparse.ArgumentParser("sweep")
    ap.add_argument("--check-addresses", required=True, help="file, one address per line")
    ap.add_argument("--chain", default="btc")
    args = ap.parse_args()

    bloom = open_bloom(Path(cfg.bloom_dir) / f"{args.chain}.bloom")
    if not bloom:
        raise SystemExit(f"no index at {cfg.bloom_dir}/{args.chain}.bloom — run build-index")
    hit = 0
    with open(args.check_addresses) as f:
        for line in f:
            addr = line.strip()
            if addr and bloom.check(addr):
                hit += 1
                print(addr)
    print(f"{hit} funded of the checked set")