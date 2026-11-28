"""Milk Sad / Trust Wallet style 32-bit MT19937 seed enumeration.

std::mt19937 seeded with a single uint32 via init_genrand. Python's random
module uses init_by_array and will NOT match, so MT is reimplemented here.
"""
from __future__ import annotations

from typing import Iterator

from bip_utils import Bip39MnemonicGenerator

_N, _M = 624, 397
_MATRIX_A = 0x9908B0DF


class MT19937:
    def __init__(self, seed: int) -> None:
        self.mt = [0] * _N
        self.mt[0] = seed & 0xFFFFFFFF
        for i in range(1, _N):
            self.mt[i] = (1812433253 * (self.mt[i - 1] ^ (self.mt[i - 1] >> 30)) + i) & 0xFFFFFFFF
        self.idx = _N

    def _twist(self) -> None:
        for i in range(_N):
            y = (self.mt[i] & 0x80000000) | (self.mt[(i + 1) % _N] & 0x7FFFFFFF)
            self.mt[i] = self.mt[(i + _M) % _N] ^ (y >> 1)
            if y & 1:
                self.mt[i] ^= _MATRIX_A
        self.idx = 0

    def next32(self) -> int:
        if self.idx >= _N:
            self._twist()
        y = self.mt[self.idx]
        self.idx += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        y ^= y >> 18
        return y & 0xFFFFFFFF


def mnemonic_from_seed32(seed32: int) -> str:
    mt = MT19937(seed32)
    entropy = b"".join(mt.next32().to_bytes(4, "big") for _ in range(8))  # 256 bits
    return Bip39MnemonicGenerator().FromEntropy(entropy)


def iter_range(start: int, end: int) -> Iterator[tuple[int, str]]:
    for s in range(start, end):
        yield s, mnemonic_from_seed32(s)