import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from app.config import settings
from app.handlers import start, crops, chat
from app.services import db
from app.services.scheduler import reminder_loop


async def main() -> None:
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logger = logging.getLogger(__name__)

    db.init_db()

    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Register routers (crops before generic chat)
    dp.include_router(start.router)
    dp.include_router(crops.router)
    dp.include_router(chat.router)

    reminder_task = asyncio.create_task(reminder_loop(bot))
    await bot.set_my_commands([
        BotCommand(command="plan", description="График текущей культуры"),
        BotCommand(command="time", description="Время напоминаний (МСК)"),
        BotCommand(command="reminders", description="Вкл/выкл напоминания"),
        BotCommand(command="finish", description="Завершить текущий курс"),
        BotCommand(command="memory", description="Что я запомнил"),
        BotCommand(command="help", description="Справка"),
    ])
    logger.info("Starting bot polling...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
