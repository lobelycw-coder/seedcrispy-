"""Build a funded-address Bloom filter from a text/CSV dump."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from chains import CHAINS
from indexer.bloom import Bloom

ADDR_RE = re.compile(r"\b(?:[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-z0-9]{25,62}|0x[a-fA-F0-9]{40}|T[1-9A-HJ-NP-Za-km-z]{33}|[1-9A-HJ-NP-Za-km-z]{32,44})\b")


def build(input_path: Path, chain: str, out_dir: Path, fpr: float = 0.01) -> Path:
    chain_obj = CHAINS[chain]
    out = out_dir / f"{chain}.bloom"
    lines = 0
    with open(input_path, "r", errors="ignore") as f:
        for _ in f:
            lines += 1
    print(f"indexing ~{lines} lines into {out} (fpr={fpr})")

    bloom = Bloom(out, n_items=lines, fpr=fpr, writable=True)
    added = 0
    try:
        with open(input_path, "r", errors="ignore") as f:
            for line in f:
                m = ADDR_RE.search(line)
                if not m:
                    continue
                bloom.add(chain_obj.normalize(m.group(0)))
                added += 1
                if added % 500_000 == 0:
                    print(f"  {added} ...", flush=True)
    finally:
        bloom.flush()
        bloom.close()
    print(f"done: {added} addresses -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
    return out


if __name__ == "__main__":
    build(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "btc", Path("./data/bloom"))