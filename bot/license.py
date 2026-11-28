from __future__ import annotations

from core import store


def seed_from_env(keys: set[str]) -> None:
    if keys:
        store.seed_licenses(keys)


def redeem(key: str, user_id: int) -> bool:
    return store.redeem(key.strip().upper(), user_id)


def is_licensed(user_id: int) -> bool:
    return store.licensed(user_id)