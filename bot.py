from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, ErrorEvent

from config import load_config
from db import Database
from handlers import aura, common, photos, stats

logger = logging.getLogger(__name__)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = load_config()
    db = Database(config.db_path)
    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )
    dp = Dispatcher(config=config, db=db)

    dp.include_router(common.router)
    dp.include_router(photos.router)
    dp.include_router(stats.router)
    dp.include_router(aura.router)

    @dp.errors()
    async def on_error(event: ErrorEvent) -> bool:
        logger.error(
            "Update failed: %s",
            event.exception,
            exc_info=event.exception,
        )
        return True

    dp.shutdown.register(aura.cancel_pending)

    await bot.set_my_commands(
        [
            BotCommand(command="stats", description="Топ ауры в чате"),
            BotCommand(command="help", description="Как работает бот"),
            BotCommand(
                command="setphoto",
                description="Картинки для +ауры и -ауры (админ)",
            ),
        ]
    )

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
        )
    finally:
        await bot.session.close()
        db.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit) as exc:
        if str(exc):
            print(exc)
