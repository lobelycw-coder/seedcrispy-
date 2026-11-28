"""Balance reads. Returns NATIVE units; 0.0 empty, None unknown. Batched."""
from __future__ import annotations

import asyncio
from typing import Iterable

import httpx

from config import cfg

Batch = list[tuple[int, str, str, str]]  # (ident, mnemonic, chain, addr)


class Balances:
    def __init__(self, concurrency: int = 16):
        self._sem = asyncio.Semaphore(concurrency)
        self._client: httpx.AsyncClient | None = None
        self._btc_bulk = cfg.btc_bulk
        self._rpc_for = {"eth": cfg.evm_rpc, "bsc": cfg.bsc_rpc, "polygon": cfg.polygon_rpc}

    async def __aenter__(self) -> "Balances":
        self._client = httpx.AsyncClient(timeout=20.0, follow_redirects=True)
        return self

    async def __aexit__(self, *exc) -> None:
        if self._client:
            await self._client.aclose()

    async def _req(self, method: str, url: str, **kw) -> httpx.Response | None:
        for attempt in range(3):
            try:
                async with self._sem:
                    r = await self._client.request(method, url, **kw)
                if r.status_code == 429:
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                return r
            except httpx.HTTPError:
                await asyncio.sleep(0.5 * (attempt + 1))
        return None

    # ---------- chains ----------

    async def _btc_batch(self, addrs: list[str]) -> dict[str, float | None]:
        out: dict[str, float | None] = {}
        if self._btc_bulk:
            r = await self._req("POST", f"{cfg.btc_api}/addresses", json=addrs)
            if r is not None and r.status_code == 200:
                for item in r.json():
                    st = item.get("chain_stats") or {}
                    out[item.get("address")] = (
                        st.get("funded_txo_sum", 0) - st.get("spent_txo_sum", 0)
                    )
                return out
            self._btc_bulk = False
        results = await asyncio.gather(*(self._btc_one(a) for a in addrs))
        out.update(dict(zip(addrs, results)))
        return out

    async def _btc_one(self, addr: str) -> float | None:
        r = await self._req("GET", f"{cfg.btc_api}/address/{addr}")
        if not r or r.status_code != 200:
            return None
        st = r.json().get("chain_stats") or {}
        return st.get("funded_txo_sum", 0) - st.get("spent_txo_sum", 0)

    async def _evm_batch(self, url: str, addrs: list[str]) -> dict[str, float | None]:
        out: dict[str, float | None] = {}
        payload = [{"jsonrpc": "2.0", "id": i, "method": "eth_getBalance",
                    "params": [a, "latest"]} for i, a in enumerate(addrs)]
        r = await self._req("POST", url, json=payload)
        if r is None or r.status_code != 200:
            return {a: None for a in addrs}
        for item in r.json():
            idx = item.get("id")
            if not isinstance(idx, int) or idx >= len(addrs):
                continue
            res = item.get("result")
            out[addrs[idx]] = int(res, 16) if res else None
        return out

    async def _sol_batch(self, addrs: list[str]) -> dict[str, float | None]:
        payload = {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
                   "params": [addrs, {"encoding": "base64"}]}
        r = await self._req("POST", cfg.sol_rpc, json=payload)
        if r is None or r.status_code != 200:
            return {a: None for a in addrs}
        try:
            vals = r.json()["result"]["value"]
        except (KeyError, TypeError):
            return {a: None for a in addrs}
        return {a: (v or {}).get("lamports", 0) for a, v in zip(addrs, vals)}

    async def _tron_batch(self, addrs: list[str]) -> dict[str, float | None]:
        results = await asyncio.gather(*(self._tron_one(a) for a in addrs))
        return dict(zip(addrs, results))

    async def _tron_one(self, addr: str) -> float | None:
        headers = {"TRON-PRO-API-KEY": cfg.tron_key} if cfg.tron_key else {}
        r = await self._req("GET", f"{cfg.tron_api}/v1/accounts/{addr}", headers=headers)
        if not r or r.status_code != 200:
            return None
        data = r.json().get("data") or []
        if not data:
            return 0.0
        trx = data[0].get("balance", 0)
        usdt = sum(int(v) for t in (data[0].get("trc20") or []) for v in t.values())
        # express USDT at $1 in TRX-equivalent units
        from prices import prices
        trx_usd = prices.usd("tron") or 0.25
        return trx + usdt / trx_usd

    # ---------- entry point ----------

    async def check_many(self, batch: Batch) -> dict[tuple[str, str], float | None]:
        by_chain: dict[str, list[str]] = {}
        for _, _, chain, addr in batch:
            by_chain.setdefault(chain, []).append(addr)

        out: dict[tuple[str, str], float | None] = {}
        tasks = []
        for chain, addrs in by_chain.items():
            addrs = list(dict.fromkeys(addrs))
            if chain == "btc":
                coro = self._btc_batch(addrs)
            elif chain == "sol":
                coro = self._sol_batch(addrs)
            elif chain == "tron":
                coro = self._tron_batch(addrs)
            elif chain in self._rpc_for:
                coro = self._evm_batch(self._rpc_for[chain], addrs)
            else:
                continue
            tasks.append((chain, addrs, coro))

        for chain, addrs, coro in tasks:
            try:
                res = await coro
            except Exception:
                res = {a: None for a in addrs}
            for a in addrs:
                out[(chain, a)] = res.get(a)

        # retry unknowns once
        retry = [(c, a) for (c, a), v in out.items() if v is None]
        if retry:
            await asyncio.sleep(0.4)
            for chain, addr in retry:
                try:
                    if chain == "btc":
                        out[(chain, addr)] = await self._btc_one(addr)
                    elif chain == "tron":
                        out[(chain, addr)] = await self._tron_one(addr)
                    elif chain in self._rpc_for:
                        res = await self._evm_batch(self._rpc_for[chain], [addr])
                        out[(chain, addr)] = res.get(addr)
                except Exception:
                    pass
        return out