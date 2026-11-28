"""mmap-backed Bloom filter. Read-only in workers, writable during build."""
from __future__ import annotations

import hashlib
import math
import mmap
import os
import struct
from pathlib import Path

HEADER = struct.Struct("<QQQ")  # n_bits, k, n_items
HEADER_LEN = HEADER.size


class Bloom:
    def __init__(self, path: Path, n_items: int = 0, fpr: float = 0.01, writable: bool = False):
        self.path = Path(path)
        if writable:
            n_bits = max(64, int(-n_items * math.log(fpr) / (math.log(2) ** 2)))
            self.k = max(1, round(n_bits / max(1, n_items) * math.log(2)))
            self.n_bits = n_bits
            self.n_items = n_items
            size = HEADER_LEN + (n_bits + 7) // 8
            with open(self.path, "wb") as f:
                f.write(b"\0" * size)
            self._fh = open(self.path, "r+b")
            self._fh.write(HEADER.pack(n_bits, self.k, n_items))
            self._fh.flush()
            self.buf = mmap.mmap(self._fh.fileno(), 0)
        else:
            self._fh = open(self.path, "rb")
            self.n_bits, self.k, self.n_items = HEADER.unpack(self._fh.read(HEADER_LEN))
            self.buf = mmap.mmap(self._fh.fileno(), 0, access=mmap.ACCESS_READ)
        self._base = HEADER_LEN

    def _hashes(self, item: str) -> tuple[int, int]:
        h = hashlib.blake2b(item.encode(), digest_size=16).digest()
        return int.from_bytes(h[:8], "little"), int.from_bytes(h[8:], "little")

    def add(self, item: str) -> None:
        h1, h2 = self._hashes(item)
        for i in range(self.k):
            bit = (h1 + i * h2) % self.n_bits
            self.buf[self._base + (bit >> 3)] |= 1 << (bit & 7)

    def check(self, item: str) -> bool:
        h1, h2 = self._hashes(item)
        for i in range(self.k):
            bit = (h1 + i * h2) % self.n_bits
            if not self.buf[self._base + (bit >> 3)] & (1 << (bit & 7)):
                return False
        return True

    def flush(self) -> None:
        if not self.buf.closed:
            self.buf.flush()

    def close(self) -> None:
        try:
            self.buf.close()
        finally:
            self._fh.close()


def open_bloom(path: Path) -> Bloom | None:
    p = Path(path)
    if not p.exists() or p.stat().st_size <= HEADER_LEN:
        return None
    return Bloom(p)