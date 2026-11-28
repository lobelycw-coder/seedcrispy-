from __future__ import annotations

from typing import Iterator

from bip_utils import Bip39MnemonicGenerator, Bip39WordsNum


class RandomSource:
    """Unbounded uniform 12-word stream. Baseline only."""

    def __iter__(self) -> Iterator[tuple[int, str]]:
        i = 0
        while True:
            yield i, Bip39MnemonicGenerator().FromWordsNumber(Bip39WordsNum.WORDS_NUM_12)
            i += 1