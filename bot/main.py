from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from bot import license
from config import cfg
from core import store
from core.worker import Scanner
from sources import partial
from sources.corpus import CorpusSource
from sources.random_seeds import RandomSource
from sources.weak32 import Weak32Source

router = Router()
_current: Scanner | None = None


def _guard(msg: Message) -> bool:
    return license.is_licensed(msg.from_user.id) or msg.from_user.id in cfg.admin_ids


@router.message(Command("start"))
async def start(msg: Message) -> None:
    await msg.answer(
        "seedcrispy\n\n"
        "/license KEY — activate\n"
        "/scan random|corpus|weak32\n"
        "/solve word word ? word ...\n"
        "/status /hits /stop\n\n"
        "Random finds dust. Corpus and weak32 find wallets."
    )


@router.message(Command("license"))
async def redeem(msg: Message, command: CommandObject) -> None:
    key = (command.args or "").strip()
    if not key:
        return await msg.answer("usage: /license SEED-XXXX")
    ok = license.redeem(key, msg.from_user.id)
    await msg.answer("activated" if ok else "invalid or already used")


@router.message(Command("scan"))
async def scan(msg: Message, command: CommandObject) -> None:
    global _current
    if not _guard(msg):
        return await msg.answer("no license — /license KEY")
    if _current:
        return await msg.answer("already running — /stop first")

    mode = (command.args or "random").split()[0]

    if mode == "corpus":
        path = cfg.db_path.parent / "corpus.txt"
        if not path.exists():
            return await msg.answer(f"put a seed dump at {path}")
        src = CorpusSource(path, int(store.get_cursor("corpus", "0")), cursor="corpus")
    elif mode == "weak32":
        src = Weak32Source(int(store.get_cursor("weak32", "0")), 2**32, cursor="weak32")
    elif mode == "random":
        src = RandomSource()
    else:
        return await msg.answer("modes: random | corpus | weak32")

    _current = Scanner(src)
    await msg.answer(f"scanning {mode} on {_current.threads} threads")
    asyncio.create_task(_drive(msg, _current))


async def _drive(msg: Message, scanner: Scanner) -> None:
    global _current
    try:
        await scanner.run()
    finally:
        _current = None
    await msg.answer(
        f"stopped — tested {scanner.stats['tested']}, "
        f"prefiltered {scanner.stats['prefiltered']}, found {scanner.stats['found']}"
    )


@router.message(Command("solve"))
async def solve(msg: Message, command: CommandObject) -> None:
    if not _guard(msg):
        return await msg.answer("no license")
    tpl = (command.args or "").strip()
    if not tpl:
        return await msg.answer("usage: /solve word word ? word ...")
    found = 0
    try:
        for phrase in partial.solve(tpl):
            found += 1
            await msg.answer(f"`{phrase}`", parse_mode="Markdown")
            if found >= 40:
                break
    except ValueError as exc:
        await msg.answer(str(exc))


@router.message(Command("status"))
async def status(msg: Message) -> None:
    if not _current:
        return await msg.answer("idle")
    s = _current.stats
    await msg.answer(f"running — tested {s['tested']} / found {s['found']} / errors {s['errors']}")


@router.message(Command("hits"))
async def hits(msg: Message) -> None:
    rows = store.recent_hits(10)
    if not rows:
        return await msg.answer("no hits yet")
    for r in rows:
        await msg.answer(f"{r['chain']} ${r['usd']:.2f}\n`{r['mnemonic']}`",
                         parse_mode="Markdown")


@router.message(Command("stop"))
async def stop(msg: Message) -> None:
    if _current:
        _current.stop()
        await msg.answer("stopping")
    else:
        await msg.answer("not running")


@router.message(F.text)
async def fallback(msg: Message) -> None:
    await msg.answer("unknown — /start")


async def main() -> None:
    if not cfg.bot_token:
        raise SystemExit("BOT_TOKEN missing in .env")
    cfg.ensure_dirs()
    license.seed_from_env(cfg.license_keys)
    bot = Bot(cfg.bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    print("bot up")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())