import asyncio
import logging
from datetime import datetime

from aiogram import Bot

from app.keyboards.menus import crop_label, reminder_kb
from app.services import db
from app.services.schedules import SCHEDULES

logger = logging.getLogger(__name__)


async def reminder_loop(bot: Bot) -> None:
    logger.info("Reminder scheduler started (Europe/Moscow)")
    while True:
        try:
            now = datetime.now(db.MSK)
            today_str = now.strftime("%Y-%m-%d")
            due = db.get_due_reminders(now.hour, today_str)

            for item in due:
                user_id = item["user_id"]
                crop = item["crop"]
                steps = SCHEDULES.get(crop, [])
                idx = item["step_index"]

                if idx >= len(steps):
                    continue

                step = steps[idx]
                text = (
                    f"{crop_label(crop)} — напоминание на завтра\n\n"
                    f"<b>📍 {step['title']}</b>\n\n"
                    f"<b>📌 Что сделать</b>\n{step['description']}\n\n"
                    f"<b>💡 Рекомендация</b>\n{step['tip']}"
                )
                try:
                    await bot.send_message(
                        chat_id=user_id,
                        text=text,
                        reply_markup=reminder_kb(crop),
                    )
                    db.add_chat_event(user_id, "bot", "reminder", text, {"crop": crop})
                    db.mark_reminded(user_id, crop, today_str)
                except Exception:
                    logger.exception("Failed to send reminder to user %s (%s)", user_id, crop)
        except Exception:
            logger.exception("Error in reminder_loop")

        await asyncio.sleep(60)
