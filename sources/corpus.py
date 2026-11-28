"""Replay a leaked seed corpus. This is the source that actually produces hits."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

from bip_utils import Bip39ChecksumError, Bip39MnemonicValidator

VALIDATOR = Bip39MnemonicValidator()
WORD_RE = re.compile(r"[a-z]{3,8}")


def iter_seeds(path: Path, resume_offset: int = 0) -> Iterator[tuple[int, str]]:
    with open(path, "rb") as f:
        f.seek(resume_offset)
        while True:
            start = f.tell()
            line = f.readline()
            if not line:
                return
            text = line.decode("utf-8", "ignore").lower()
            words = WORD_RE.findall(text)
            for size in (12, 15, 18, 21, 24):
                for i in range(0, len(words) - size + 1):
                    cand = " ".join(words[i:i + size])
                    try:
                        VALIDATOR.Validate(cand)
                    except (Bip39ChecksumError, ValueError):
                        continue
                    yield start, cand