"""Live USD prices -> per-chain native thresholds. Never blocks the hot path."""
from __future__ import annotations

import asyncio
import time

import httpx

from config import cfg

# coin -> coingecko id
COIN_ID = {
    "btc": "bitcoin",
    "eth": "ethereum",
    "bsc": "binancecoin",
    "polygon": "matic-network",
    "tron": "tron",
    "sol": "solana",
}
# native units per 1 USD-denominated unit, for chains where we read whole coins
NATIVE_DIV = {"btc": 1e8, "eth": 1e18, "bsc": 1e18, "polygon": 1e18, "tron": 1e6, "sol": 1e9}

FALLBACK_USD = {"btc": 95000.0, "eth": 3000.0, "bsc": 600.0,
                "polygon": 0.45, "tron": 0.25, "sol": 180.0}


class Prices:
    def __init__(self) -> None:
        self._usd = dict(FALLBACK_USD)
        self._ts = 0.0
        self._lock = asyncio.Lock()
        self._fail = 0

    async def refresh(self, force: bool = False) -> None:
        if not force and time.time() - self._ts < cfg.price_ttl:
            return
        async with self._lock:
            if not force and time.time() - self._ts < cfg.price_ttl:
                return
            ids = ",".join({COIN_ID[c] for c in COIN_ID if COIN_ID[c] in cfg.price_ids} | set(cfg.price_ids))
            try:
                async with httpx.AsyncClient(timeout=10) as c:
                    r = await c.get(cfg.price_api, params={"ids": ids, "vs_currencies": "usd"})
                r.raise_for_status()
                data = r.json()
                for chain, cid in COIN_ID.items():
                    if cid in data and "usd" in data[cid]:
                        self._usd[chain] = float(data[cid]["usd"])
                self._ts = time.time()
                self._fail = 0
            except Exception:
                self._fail += 1

    @property
    def stale(self) -> bool:
        return time.time() - self._ts > cfg.price_ttl * 4

    def usd(self, chain: str) -> float:
        return self._usd.get(chain, 0.0)

    def native_threshold(self, chain: str) -> float:
        """Min native amount worth reporting. 0.0 when prices are unusable."""
        price = self.usd(chain)
        if price <= 0:
            return 0.0
        return cfg.min_balance_usd / price * NATIVE_DIV.get(chain, 1e18)

    def to_usd(self, chain: str, native: float) -> float:
        return native / NATIVE_DIV.get(chain, 1e18) * self.usd(chain)


prices = Prices()