from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, Union

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile, Message, ReactionTypeEmoji

from assets import cache_file_id, pick_image
from config import Config
from db import Database
from formatting import double_caption, single_caption, summary_caption

logger = logging.getLogger(__name__)
router = Router(name="aura")


@dataclass
class GifItem:
    message_id: int


@dataclass
class PendingBatch:
    chat_id: int
    user_id: int
    full_name: str
    username: Optional[str]
    thread_id: Optional[int]
    items: List[GifItem] = field(default_factory=list)
    seen: Set[int] = field(default_factory=set)
    generation: int = 0
    task: Optional[asyncio.Task] = None


@dataclass
class AppliedEvent:
    item: GifItem
    delta: int
    total: int


PENDING: Dict[Tuple[int, int, int], PendingBatch] = {}


def _is_gif(message: Message) -> bool:
    if message.animation is not None:
        return True
    document = message.document
    return bool(document and document.mime_type == "image/gif")


def _random_delta(config: Config) -> int:
    return random.randint(config.aura_min, config.aura_max)


@router.message(F.animation | F.document)
async def on_gif(message: Message, bot: Bot, config: Config, db: Database) -> None:
    if not _is_gif(message):
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    if message.chat.type == ChatType.PRIVATE:
        await message.answer(
            "Я считаю ауру в группах. Добавь меня в группу и кидай гифки там."
        )
        return
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    db.upsert_user(
        message.chat.id,
        message.from_user.id,
        message.from_user.full_name,
        message.from_user.username,
    )

    key = (
        message.chat.id,
        message.from_user.id,
        message.message_thread_id or 0,
    )

    batch = PENDING.get(key)
    if batch is None:
        batch = PendingBatch(
            chat_id=message.chat.id,
            user_id=message.from_user.id,
            full_name=message.from_user.full_name,
            username=message.from_user.username,
            thread_id=message.message_thread_id,
        )
        PENDING[key] = batch

    if message.message_id in batch.seen:
        return
    batch.seen.add(message.message_id)
    batch.items.append(GifItem(message_id=message.message_id))
    if batch.thread_id is None:
        batch.thread_id = message.message_thread_id

    batch.generation += 1
    generation = batch.generation
    batch.task = asyncio.create_task(
        _process_later(key, generation, bot, config, db)
    )


async def _process_later(
    key: Tuple[int, int, int],
    generation: int,
    bot: Bot,
    config: Config,
    db: Database,
) -> None:
    try:
        await asyncio.sleep(config.delay_seconds)
        batch = PENDING.get(key)
        if batch is None or batch.generation != generation:
            return
        PENDING.pop(key, None)
        await _handle_batch(batch, bot, config, db)
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Failed to process aura batch %s", key)


async def _handle_batch(
    batch: PendingBatch, bot: Bot, config: Config, db: Database
) -> None:
    applied: List[AppliedEvent] = []
    for item in batch.items:
        delta = _random_delta(config)
        total = db.apply_event(
            batch.chat_id,
            item.message_id,
            batch.user_id,
            batch.full_name,
            batch.username,
            delta,
        )
        if total is None:
            continue
        applied.append(AppliedEvent(item=item, delta=delta, total=total))

    if not applied:
        return

    if len(applied) >= 3:
        await _react_many(batch, applied, bot)
    elif len(applied) == 2:
        deltas = [event.delta for event in applied]
        total = sum(deltas)
        photo_key = "photo_plus" if total >= 0 else "photo_minus"
        photo_kind = "plus" if total >= 0 else "minus"
        await _send_result(
            batch=batch,
            bot=bot,
            reply_to=applied[0].item.message_id,
            photo=_pick_photo(db, photo_key, photo_kind),
            caption=double_caption(batch.user_id, batch.full_name, deltas),
        )
    else:
        only = applied[0]
        photo_key = "photo_plus" if only.delta >= 0 else "photo_minus"
        photo_kind = "plus" if only.delta >= 0 else "minus"
        await _send_result(
            batch=batch,
            bot=bot,
            reply_to=only.item.message_id,
            photo=_pick_photo(db, photo_key, photo_kind),
            caption=single_caption(batch.user_id, batch.full_name, only.delta),
        )


def _pick_photo(
    db: Database, setting_key: str, asset_kind: str
) -> Optional[Union[str, FSInputFile]]:
    file_id = db.get_setting(setting_key)
    if file_id:
        return file_id
    return pick_image(asset_kind)


async def _react_many(
    batch: PendingBatch,
    applied: List[AppliedEvent],
    bot: Bot,
) -> None:
    failures = 0
    for event in applied:
        emoji = "👍" if event.delta >= 0 else "👎"
        try:
            await bot.set_message_reaction(
                chat_id=batch.chat_id,
                message_id=event.item.message_id,
                reaction=[ReactionTypeEmoji(emoji=emoji)],
            )
        except TelegramAPIError as exc:
            failures += 1
            logger.warning(
                "Reaction failed for %s/%s: %s",
                batch.chat_id,
                event.item.message_id,
                exc,
            )

    if failures == len(applied):
        await _send_result(
            batch=batch,
            bot=bot,
            reply_to=applied[0].item.message_id,
            photo=None,
            caption=summary_caption(
                batch.user_id,
                batch.full_name,
                [event.delta for event in applied],
            ),
        )


async def _send_result(
    batch: PendingBatch,
    bot: Bot,
    reply_to: int,
    photo: Optional[Union[str, FSInputFile]],
    caption: str,
) -> None:
    kwargs = {
        "chat_id": batch.chat_id,
        "reply_to_message_id": reply_to,
        "allow_sending_without_reply": True,
    }
    if batch.thread_id is not None:
        kwargs["message_thread_id"] = batch.thread_id

    if photo:
        try:
            sent = await bot.send_photo(
                photo=photo, caption=caption, **kwargs
            )
            if isinstance(photo, FSInputFile) and sent is not None and sent.photo:
                cache_file_id(photo.path, sent.photo[-1].file_id)
            return
        except (TelegramAPIError, OSError) as exc:
            logger.warning(
                "send_photo failed for %s: %s; falling back to text",
                batch.chat_id,
                exc,
            )

    try:
        await bot.send_message(text=caption, **kwargs)
    except TelegramAPIError:
        logger.exception("Failed to send aura result to %s", batch.chat_id)


async def cancel_pending(*_args, **_kwargs) -> None:
    tasks = [
        batch.task
        for batch in PENDING.values()
        if batch.task is not None and not batch.task.done()
    ]
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    PENDING.clear()
