import asyncio
import logging
import os

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from app.config import settings
from app.handlers import start, crops, chat
from app.services import db
from app.services.scheduler import reminder_loop
from app.web import create_app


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

    # Mini App (chat history) — serve over HTTP on Railway's PORT
    port = int(os.environ.get("PORT", "8080"))
    web_app = create_app()
    web_app["bot"] = bot  # Mini App sends go through the same bot pipeline
    web_runner = aiohttp.web.AppRunner(web_app)
    await web_runner.setup()
    web_site = aiohttp.web.TCPSite(web_runner, "0.0.0.0", port)
    await web_site.start()
    logger.info("Mini App server listening on port %s", port)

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
        BotCommand(command="miniapp", description="📱 Открыть историю запросов"),
    ])

    # Permanent Mini App button next to the message input in the bot chat.
    # (If Telegram rejects the URL here, entry still works via the reply-menu
    # button, /miniapp command and the pinned /start message.)
    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="📜 История",
                web_app=WebAppInfo(url=settings.web_app_url),
            )
        )
        logger.info("Chat menu button set to Mini App: %s", settings.web_app_url)
    except Exception:
        logger.exception("Failed to set chat menu button (other entry points remain)")

    logger.info("Starting bot polling...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()
        try:
            await web_runner.cleanup()
        except Exception:
            pass


if __name__ == "__main__":
    asyncio.run(main())
