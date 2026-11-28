"""Uniform random 12-word generator. Pure theater, but it's the baseline."""
from __future__ import annotations

import secrets

from bip_utils import Bip39MnemonicGenerator, Bip39WordsNum


def generate() -> str:
    return Bip39MnemonicGenerator().FromWordsNumber(Bip39WordsNum.WORDS_NUM_12)