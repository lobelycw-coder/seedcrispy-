from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from config import cfg
from core import store
from core.worker import Scanner
from sources import corpus, partial, random_seeds, weak32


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
        for i, phrase in enumerate(partial.solve(a.template)):
            print(phrase)
            if i + 1 >= a.limit:
                break
        return

    if a.source == "corpus":
        if not a.corpus:
            raise SystemExit("--corpus required")
        offset = int(store.get_cursor("corpus", "0"))
        src = lambda: corpus.iter_seeds(Path(a.corpus), offset)
    elif a.source == "weak32":
        src = lambda: weak32.iter_range(a.start, a.end)
    else:
        src = lambda: ((i, random_seeds.generate()) for i in range(2**63))

    scanner = Scanner(src, a.threads)
    try:
        asyncio.run(scanner.run())
    except KeyboardInterrupt:
        print("\ninterrupted", scanner.stats)


if __name__ == "__main__":
    main()