"""Chain table: derivation coin, RPC, address normalization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from bip_utils import Bip44Coins


@dataclass(frozen=True)
class Chain:
    key: str
    coin: Bip44Coins
    normalize: Callable[[str], str]
    evm: bool = False


def _evm_norm(a: str) -> str:
    return a.lower()


def _raw_norm(a: str) -> str:
    return a


CHAINS: dict[str, Chain] = {
    "btc": Chain("btc", Bip44Coins.BITCOIN, _raw_norm),
    "eth": Chain("eth", Bip44Coins.ETHEREUM, _evm_norm, evm=True),
    "bsc": Chain("bsc", Bip44Coins.ETHEREUM, _evm_norm, evm=True),
    "polygon": Chain("polygon", Bip44Coins.ETHEREUM, _evm_norm, evm=True),
    "tron": Chain("tron", Bip44Coins.TRON, _raw_norm),
    "sol": Chain("sol", Bip44Coins.SOLANA, _raw_norm),
}

# one derivation per distinct coin; evm aliases reuse the eth address
DERIVE_PLAN: list[tuple[str, list[str]]] = [
    ("btc", ["btc"]),
    ("eth", ["eth", "bsc", "polygon"]),
    ("tron", ["tron"]),
    ("sol", ["sol"]),
]

DEFAULT_ADDRESS_COUNT = 120