"""seed -> (chain, address) for the configured derivation plan."""
from __future__ import annotations

from bip_utils import Bip44, Bip44Changes

from chains import CHAINS, DEFAULT_ADDRESS_COUNT, DERIVE_PLAN


def derive(seed_bytes: bytes, count: int = DEFAULT_ADDRESS_COUNT) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for derive_chain, aliases in DERIVE_PLAN:
        coin = CHAINS[derive_chain].coin
        root = Bip44.FromSeed(seed_bytes, coin).Purpose().Coin().Account(0).Change(
            Bip44Changes.CHAIN_EXT
        )
        for idx in range(count):
            addr = root.AddressIndex(idx).PublicKey().ToAddress()
            for alias in aliases:
                out.append((alias, CHAINS[alias].normalize(addr)))
    return out