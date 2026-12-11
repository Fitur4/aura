from __future__ import annotations

from typing import Optional

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import Message

from config import Config
from db import Database
from assets import list_images

router = Router(name="photos")

PLUS_WORDS = {"plus", "+", "плюс", "плюсовая", "up", "вверх"}
MINUS_WORDS = {"minus", "-", "минус", "минусовая", "down", "вниз"}


def _target(message: Message) -> Optional[str]:
    text = message.text or message.caption or ""
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        return None
    arg = parts[1].strip().lower()
    if arg in PLUS_WORDS:
        return "plus"
    if arg in MINUS_WORDS:
        return "minus"
    return None


def _photo_file_id(message: Message) -> Optional[str]:
    photos = message.photo
    if not photos and message.reply_to_message is not None:
        photos = message.reply_to_message.photo
    if not photos:
        return None
    return photos[-1].file_id


async def _can_manage(
    bot: Bot, message: Message, config: Config
) -> bool:
    if message.chat.type == ChatType.PRIVATE:
        if config.owner_id is None:
            return True
        return bool(
            message.from_user and message.from_user.id == config.owner_id
        )
    if message.from_user is None or message.from_user.is_bot:
        return False
    try:
        member = await bot.get_chat_member(
            message.chat.id, message.from_user.id
        )
    except TelegramAPIError:
        return False
    return member.status in (
        ChatMemberStatus.CREATOR,
        ChatMemberStatus.ADMINISTRATOR,
    )


def _status_text(db: Database) -> str:
    plus_override = bool(db.get_setting("photo_plus"))
    minus_override = bool(db.get_setting("photo_minus"))
    plus_assets = len(list_images("plus"))
    minus_assets = len(list_images("minus"))
    plus = "своя" if plus_override else (
        f"папка, {plus_assets}" if plus_assets else "❌"
    )
    minus = "своя" if minus_override else (
        f"папка, {minus_assets}" if minus_assets else "❌"
    )
    return f"Сейчас: +аура — {plus}, -аура — {minus}."


def _instructions(db: Database) -> str:
    return (
        "Картинки по умолчанию берутся из assets/plus и assets/minus.\n"
        "Можно задать ручной override:\n"
        "1. Отправь фото (можно сразу с подписью).\n"
        "2. Ответь на фото командой:\n"
        "   /setphoto plus — для +ауры\n"
        "   /setphoto minus — для -ауры\n\n"
        f"{_status_text(db)}"
    )


async def _setphoto(
    message: Message, bot: Bot, config: Config, db: Database
) -> None:
    if not await _can_manage(bot, message, config):
        await message.answer(
            "Настраивать картинки может только админ чата "
            "(или владелец бота в личке)."
        )
        return

    target = _target(message)
    photo = _photo_file_id(message)
    if target is None or photo is None:
        await message.answer(_instructions(db))
        return

    key = "photo_plus" if target == "plus" else "photo_minus"
    db.set_setting(key, photo)
    label = "+ауры" if target == "plus" else "-ауры"
    await message.answer(
        f"Готово: картинка для {label} сохранена.\n{_status_text(db)}"
    )


@router.message(F.photo & F.caption.startswith("/setphoto"))
async def setphoto_caption(
    message: Message, bot: Bot, config: Config, db: Database
) -> None:
    await _setphoto(message, bot, config, db)


@router.message(Command("setphoto"))
async def setphoto_command(
    message: Message, bot: Bot, config: Config, db: Database
) -> None:
    await _setphoto(message, bot, config, db)
