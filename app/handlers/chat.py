import logging

from aiogram import F, Router
from aiogram.types import Message

from app.services.gemini import generate_reply

router = Router(name="chat")
logger = logging.getLogger(__name__)


@router.message(F.text)
async def handle_text(message: Message) -> None:
    if not message.text:
        return

    try:
        reply = await generate_reply(message.text)
        await message.answer(reply)
    except Exception:
        logger.exception("Error generating reply")
        await message.answer("Произошла ошибка при обращении к ИИ. Попробуй чуть позже.")
