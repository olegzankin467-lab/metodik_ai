import io
import json
import logging

from aiogram import Bot, F, Router
from aiogram.types import FSInputFile, Message

from app.keyboards.menus import confirm_kb, crop_label
from app.services import db
from app.services.gemini import ask_agent, ask_agent_media
from app.services.guides import CROPS, get_pdf_path

router = Router(name="chat")
logger = logging.getLogger(__name__)


def _split_text(text: str, limit: int = 4000) -> list[str]:
    if len(text) <= limit:
        return [text]
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


async def _send_error(bot: Bot, chat_id: int, user_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id=chat_id, text=text)
        db.add_chat_event(user_id, "bot", "text", text)
    except Exception:
        logger.exception("Failed to send error message")


async def dispatch_result_to_chat(bot: Bot, chat_id: int, user_id: int, result: dict) -> None:
    """Send a Gemini result to a Telegram chat and mirror it into chat_events."""
    reply = result.get("reply") or "Готово."
    send_pdf = result.get("send_pdf")
    save_memory = result.get("save_memory")
    log_action = result.get("log_action")
    ask_confirm = result.get("ask_confirm")

    if save_memory:
        db.add_memory(user_id, save_memory)

    if isinstance(log_action, dict) and log_action.get("crop") in CROPS:
        db.add_log(
            user_id,
            log_action["crop"],
            log_action.get("action", "Действие"),
            log_action.get("status", "done"),
        )

    if send_pdf in CROPS:
        pdf_path = get_pdf_path(send_pdf)
        if pdf_path.exists():
            caption = f"{crop_label(send_pdf)} — методичка"
            await bot.send_document(
                chat_id=chat_id,
                document=FSInputFile(pdf_path),
                caption=caption,
            )
            db.add_chat_event(
                user_id, "bot", "document", caption, {"crop": send_pdf, "file": pdf_path.name}
            )

    reply_markup = None
    if isinstance(ask_confirm, dict):
        a_type = ask_confirm.get("type")
        a_crop = ask_confirm.get("crop")
        if a_type in ("finish_course", "skip_step", "disable_reminders") and a_crop in CROPS:
            reply_markup = confirm_kb(a_type, a_crop)

    chunks = _split_text(reply)
    for i, chunk in enumerate(chunks):
        kb = reply_markup if i == len(chunks) - 1 else None
        await bot.send_message(chat_id=chat_id, text=chunk, reply_markup=kb, parse_mode=None)
    db.add_chat_event(user_id, "bot", "text", reply)


async def _dispatch_result(message: Message, user_id: int, result: dict) -> None:
    bot: Bot = message.bot  # type: ignore[assignment]
    await dispatch_result_to_chat(bot, message.chat.id, user_id, result)


async def process_user_text(
    bot: Bot,
    user_id: int,
    text: str,
    *,
    source: str = "chat",
    client_id: str | None = None,
) -> None:
    """Single path for user text from Telegram chat AND from the Mini App.

    Records the incoming message into the chat mirror, asks Gemini, sends the
    reply to the Telegram chat and mirrors it back — so both surfaces stay
    fully in sync.
    """
    db.add_chat_event(
        user_id, "user", "text", text, {"source": source, "client_id": client_id}
    )
    try:
        result = await ask_agent(user_id, text)
        await dispatch_result_to_chat(bot, user_id, user_id, result)
    except Exception:
        logger.exception("Error processing user text (source=%s)", source)
        await _send_error(
            bot, user_id, user_id, "Не удалось обработать запрос. Попробуйте повторить через минуту."
        )


@router.message(F.web_app_data)
async def handle_web_app_data(message: Message) -> None:
    """Fallback path if the Mini App is ever launched via keyboard web_app button."""
    if not message.web_app_data or not message.from_user or not message.bot:
        return
    user_id = message.from_user.id
    db.ensure_user(user_id)
    raw = message.web_app_data.data or ""
    text = raw
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict) and parsed.get("text"):
            text = str(parsed["text"])
    except Exception:
        pass
    if text.strip():
        await process_user_text(message.bot, user_id, text.strip(), source="miniapp")


@router.message(F.voice)
async def handle_voice(message: Message) -> None:
    if not message.voice or not message.from_user or not message.bot:
        return
    user_id = message.from_user.id
    db.ensure_user(user_id)
    db.add_chat_event(user_id, "user", "voice", "Голосовое сообщение")
    try:
        buf = io.BytesIO()
        await message.bot.download(message.voice, destination=buf)
        result = await ask_agent_media(user_id, buf.getvalue(), "audio/ogg")
        await _dispatch_result(message, user_id, result)
    except Exception:
        logger.exception("Error in voice handler")
        await _send_error(
            message.bot, message.chat.id, user_id,
            "Не удалось распознать голосовое сообщение. Попробуйте ещё раз.",
        )


@router.message(F.photo)
async def handle_photo(message: Message) -> None:
    if not message.photo or not message.from_user or not message.bot:
        return
    user_id = message.from_user.id
    db.ensure_user(user_id)
    caption = message.caption or ""
    db.add_chat_event(
        user_id, "user", "photo", f"[Фото] {caption}".strip(), {"caption": caption}
    )
    try:
        largest = message.photo[-1]
        buf = io.BytesIO()
        await message.bot.download(largest, destination=buf)
        result = await ask_agent_media(
            user_id,
            buf.getvalue(),
            "image/jpeg",
            caption=caption,
        )
        await _dispatch_result(message, user_id, result)
    except Exception:
        logger.exception("Error in photo handler")
        await _send_error(
            message.bot, message.chat.id, user_id,
            "Не удалось обработать фото. Попробуйте ещё раз.",
        )


@router.message(F.text)
async def handle_text(message: Message) -> None:
    if not message.text or not message.from_user or not message.bot:
        return
    user_id = message.from_user.id
    db.ensure_user(user_id)
    await process_user_text(message.bot, user_id, message.text, source="chat")
