from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from config import cfg
from core import store
from core.worker import Scanner
from sources import partial
from sources.corpus import CorpusSource
from sources.random_seeds import RandomSource
from sources.weak32 import Weak32Source


def main() -> None:
    ap = argparse.ArgumentParser("seedhunter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build-index")
    b.add_argument("--input", required=True)
    b.add_argument("--chain", default="btc")
    b.add_argument("--fpr", type=float, default=0.01)

    s = sub.add_parser("scan")
    s.add_argument("--source", required=True, choices=["random", "corpus", "weak32"])
    s.add_argument("--corpus")
    s.add_argument("--start", type=int, default=0)
    s.add_argument("--end", type=int, default=2**32)
    s.add_argument("--threads", type=int)

p = sub.add_parser("solve")
    p.add_argument("--template", required=True)
    p.add_argument("--known-address", help="stop when this address appears")
    p.add_argument("--limit", type=int, default=50)
    
    sub.add_parser("bot")

    a = ap.parse_args()
    cfg.ensure_dirs()

    if a.cmd == "build-index":
        from indexer.build_bloom import build
        build(Path(a.input), a.chain, cfg.bloom_dir, a.fpr)
        return

    if a.cmd == "bot":
        from bot.main import main as bot_main
        asyncio.run(bot_main())
        return

    if a.cmd == "solve":
        from bip_utils import Bip39SeedGenerator
        from chains import CHAINS
        from core.derive import derive

        target = a.known_address.strip() if a.known_address else None
        for i, phrase in enumerate(partial.solve(a.template)):
            if target:
                seed = Bip39SeedGenerator(phrase).Generate()
                addrs = {CHAINS[c].normalize(x) for c, x in derive(seed)}
                if target not in addrs:
                    if i % 5000 == 0:
                        print(f"  {i} checked", end="\r")
                    continue
                print(f"\nMATCH: {phrase}")
                break
            print(phrase)
            if i + 1 >= a.limit:
                break
                
    if a.source == "corpus":
        if not a.corpus:
            raise SystemExit("--corpus required")
        src = CorpusSource(a.corpus, int(store.get_cursor("corpus", "0")))
    elif a.source == "weak32":
        src = Weak32Source(a.start, a.end)
    else:
        src = RandomSource()

    try:
        asyncio.run(Scanner(src, a.threads).run())
    except KeyboardInterrupt:
        print("\ninterrupted")


if __name__ == "__main__":
    main()