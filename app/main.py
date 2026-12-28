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
        BotCommand(command="start", description="🏠 Главное меню"),
        BotCommand(command="plan", description="📋 Что и когда делать"),
        BotCommand(command="history", description="📜 Что я уже делала"),
        BotCommand(command="shop", description="🧪 Список покупок и препаратов"),
        BotCommand(command="weather", description="☀️ Погода для огорода"),
        BotCommand(command="time", description="⏰ Во сколько напоминать"),
        BotCommand(command="reminders", description="🔔 Включить или выключить напоминания"),
        BotCommand(command="finish", description="⏹ Закончить этот курс"),
        BotCommand(command="memory", description="📝 Что бот запомнил"),
        BotCommand(command="help", description="❓ Как пользоваться ботом"),
    ])
    logger.info("Starting bot polling...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
