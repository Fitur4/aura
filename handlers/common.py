from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.types import ChatMemberUpdated, Message

logger = logging.getLogger(__name__)
router = Router(name="common")

HELP_TEXT = (
    "<b>Бот ауры</b>\n\n"
    "Кидай гифку — я подожду 5 секунд и случайно начислю или сниму ауру.\n"
    "• 1 гифка — фото и результат\n"
    "• 2 гифки подряд — одно фото и два события\n"
    "• 3 и больше гифок подряд — реакции 👍/👎 на каждую\n\n"
    "<b>Команды</b>\n"
    "/stats — топ ауры в этом чате, без пингов\n"
    "/setphoto plus|minus — настроить картинки (админ)\n"
    "/help — эта справка\n\n"
    "<b>Важно:</b> бот должен видеть все сообщения. "
    "В BotFather: /setprivacy → Disable, или сделай бота админом. "
    "Для реакций тоже может понадобиться админка."
)

WELCOME_TEXT = (
    "<b>Привет! Я бот ауры.</b>\n"
    "Кидайте гифки — я случайно добавлю или сниму ауру.\n\n"
    "Чтобы я видел гифки, выключи Privacy Mode:\n"
    "BotFather → /setprivacy → выбери бота → Disable.\n"
    "Или выдай мне админку.\n\n"
    "/stats — топ ауры\n"
    "/setphoto plus|minus — картинки (админ)\n"
    "/help — помощь"
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    text = HELP_TEXT
    if message.chat.type == ChatType.PRIVATE:
        text += "\n\nДобавь меня в группу, чтобы начать считать ауру."
    await message.answer(text)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await cmd_start(message)


@router.my_chat_member()
async def on_bot_member(event: ChatMemberUpdated, bot: Bot) -> None:
    if event.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    added = event.new_chat_member.status in (
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
    )
    was_out = event.old_chat_member.status in (
        ChatMemberStatus.LEFT,
        ChatMemberStatus.KICKED,
    )
    if not (added and was_out):
        return

    try:
        await bot.send_message(event.chat.id, WELCOME_TEXT)
    except TelegramAPIError:
        logger.exception("Failed to send welcome message to %s", event.chat.id)
