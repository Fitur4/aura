from __future__ import annotations

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import Message

from db import Database
from formatting import stats_text

router = Router(name="stats")

TOP_LIMIT = 15


@router.message(Command("stats", "top"))
async def cmd_stats(message: Message, db: Database) -> None:
    if message.chat.type == ChatType.PRIVATE:
        await message.answer(
            "Статистика считается отдельно в каждой группе. "
            "Добавь меня в группу и напиши /stats там."
        )
        return
    if message.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    requester = None
    if message.from_user is not None and not message.from_user.is_bot:
        db.upsert_user(
            message.chat.id,
            message.from_user.id,
            message.from_user.full_name,
            message.from_user.username,
        )
        state = db.get_user_stats(message.chat.id, message.from_user.id)
        if state is not None:
            amount, rank, name = state
            requester = (
                message.from_user.id,
                amount,
                name or message.from_user.full_name,
                rank,
            )

    rows = db.get_top(message.chat.id, TOP_LIMIT)
    total_count, total_aura = db.get_chat_summary(message.chat.id)
    text = stats_text(
        message.chat.title or "чат",
        rows,
        total_count,
        total_aura,
        requester,
    )

    kwargs = {
        "chat_id": message.chat.id,
        "text": text,
        "disable_notification": True,
    }
    if message.message_thread_id is not None:
        kwargs["message_thread_id"] = message.message_thread_id
    await message.bot.send_message(**kwargs)
