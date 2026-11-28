from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

from bip_utils import Bip39ChecksumError, Bip39MnemonicValidator

WORD_RE = re.compile(r"[a-z]{3,8}")
VALIDATOR = Bip39MnemonicValidator()


class CorpusSource:
    """Replay a leaked seed dump from a byte offset, persisting progress."""

    def __init__(self, path: Path | str, offset: int = 0, cursor: str | None = None) -> None:
        self.path = Path(path)
        self.offset = offset
        self.cursor = cursor

    def __iter__(self) -> Iterator[tuple[int, str]]:
        n = 0
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            while True:
                start = f.tell()
                line = f.readline()
                if not line:
                    return
                n += 1
                if self.cursor and n % 5000 == 0:
                    from core import store
                    store.set_cursor(self.cursor, str(start))
                words = WORD_RE.findall(line.decode("utf-8", "ignore").lower())
                for size in (12, 15, 18, 21, 24):
                    for i in range(0, len(words) - size + 1):
                        cand = " ".join(words[i:i + size])
                        try:
                            VALIDATOR.Validate(cand)
                        except (Bip39ChecksumError, ValueError):
                            continue
                        yield start, cand