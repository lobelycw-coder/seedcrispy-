"""Solve a partial seed. 1-3 missing words in Python; use hashcat/bip39scan beyond."""
from __future__ import annotations

import itertools
from typing import Iterator

from bip_utils import Bip39ChecksumError, Bip39MnemonicValidator, Bip39WordsNum
from bip_utils.bip.bip39 import Bip39WordsListGetter

WORDLIST = Bip39WordsListGetter().GetByLanguage(
    __import__("bip_utils").Bip39Languages.ENGLISH
).GetWordsList()
VALIDATOR = Bip39MnemonicValidator()


def solve(template: str) -> Iterator[str]:
    words = template.lower().split()
    if len(words) not in (12, 15, 18, 21, 24):
        raise ValueError("template must have 12/15/18/21/24 slots")
    gaps = [i for i, w in enumerate(words) if w in {"?", "*", "_"}]
    if not gaps:
        yield " ".join(words)
        return
    if len(gaps) > 3:
        raise ValueError(f"{len(gaps)} gaps — use hashcat for 4+")
    for combo in itertools.product(WORDLIST, repeat=len(gaps)):
        cand = list(words)
        for pos, word in zip(gaps, combo):
            cand[pos] = word
        phrase = " ".join(cand)
        try:
            VALIDATOR.Validate(phrase)
        except (Bip39ChecksumError, ValueError):
            continue
        yield phrase