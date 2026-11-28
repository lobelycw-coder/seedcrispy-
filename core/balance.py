"""Balance lookups. Returns USD-ish value; 0.0 means empty, None means unknown."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from config import cfg

# rough USD prices, refreshed by hand — good enough for a min-balance filter
PRICE = {"btc": 95000.0, "eth": 3000.0, "bsc": 600.0, "polygon": 0.45,
         "tron": 0.25, "sol": 180.0}


class Balances:
    def __init__(self, concurrency: int = 12):
        self._sem = asyncio.Semaphore(concurrency)
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> "Balances":
        self._client = httpx.AsyncClient(timeout=12.0, follow_redirects=True)
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self._client:
            await self._client.aclose()

    async def _get(self, url: str, **kw: Any) -> httpx.Response | None:
        for attempt in range(3):
            try:
                async with self._sem:
                    r = await self._client.get(url, **kw)
                if r.status_code == 429:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                return r
            except httpx.HTTPError:
                await asyncio.sleep(0.5 * (attempt + 1))
        return None

    async def _post(self, url: str, payload: dict) -> httpx.Response | None:
        for attempt in range(3):
            try:
                async with self._sem:
                    r = await self._client.post(url, json=payload)
                if r.status_code == 429:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                return r
            except httpx.HTTPError:
                await asyncio.sleep(0.5 * (attempt + 1))
        return None

    async def btc(self, addr: str) -> float | None:
        r = await self._get(f"{cfg.btc_api}/address/{addr}")
        if not r or r.status_code != 200:
            return None
        d = r.json()
        sats = d["chain_stats"]["funded_txo_sum"] - d["chain_stats"]["spent_txo_sum"]
        return sats / 1e8 * PRICE["btc"]

    async def evm(self, addr: str, rpc: str) -> float | None:
        r = await self._post(rpc, {"jsonrpc": "2.0", "id": 1, "method": "eth_getBalance",
                                   "params": [addr, "latest"]})
        if not r or r.status_code != 200:
            return None
        try:
            wei = int(r.json()["result"], 16)
        except (KeyError, TypeError, ValueError):
            return None
        return wei / 1e18 * (PRICE["eth"] if "eth" in rpc or "llama" in rpc else 600.0)

    async def tron(self, addr: str) -> float | None:
        headers = {"TRON-PRO-API-KEY": cfg.tron_key} if cfg.tron_key else {}
        r = await self._get(f"{cfg.tron_api}/v1/accounts/{addr}", headers=headers)
        if not r or r.status_code != 200:
            return None
        data = r.json().get("data") or []
        if not data:
            return 0.0
        trx = data[0].get("balance", 0) / 1e6
        usdt = 0.0
        for t in data[0].get("trc20", []) or []:
            for _, amt in t.items():
                usdt += int(amt) / 1e6
        return trx * PRICE["tron"] + usdt

    async def sol(self, addr: str) -> float | None:
        r = await self._post(cfg.sol_rpc, {"jsonrpc": "2.0", "id": 1,
                                           "method": "getBalance", "params": [addr]})
        if not r or r.status_code != 200:
            return None
        try:
            lamports = r.json()["result"]["value"]
        except (KeyError, TypeError):
            return None
        return lamports / 1e9 * PRICE["sol"]

    async def check(self, chain: str, addr: str) -> float | None:
        if chain == "btc":
            return await self.btc(addr)
        if chain == "eth":
            return await self.evm(addr, cfg.evm_rpc)
        if chain == "bsc":
            return await self.evm(addr, cfg.bsc_rpc)
        if chain == "polygon":
            return await self.evm(addr, cfg.polygon_rpc)
        if chain == "tron":
            return await self.tron(addr)
        if chain == "sol":
            return await self.sol(addr)
        return None