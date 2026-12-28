import logging

from aiogram import F, Router
from aiogram.types import FSInputFile, Message

from app.keyboards.menus import confirm_kb, crop_label
from app.services import db
from app.services.gemini import ask_agent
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


@router.message(F.text)
async def handle_text(message: Message) -> None:
    if not message.text or not message.from_user:
        return

    user_id = message.from_user.id
    db.ensure_user(user_id)

    try:
        result = await ask_agent(user_id, message.text)
        reply = result.get("reply") or "Готово."
        send_pdf = result.get("send_pdf")
        save_memory = result.get("save_memory")
        log_action = result.get("log_action")
        ask_confirm = result.get("ask_confirm")

        # 1. Сохраняем заметку в долгую память, если агент выделил факт
        if save_memory:
            db.add_memory(user_id, save_memory)

        # 2. Записываем действие в журнал, если пользователь сообщил о выполненной работе
        if isinstance(log_action, dict) and log_action.get("crop") in CROPS:
            db.add_log(
                user_id,
                log_action["crop"],
                log_action.get("action", "Действие"),
                log_action.get("status", "done"),
            )

        # 3. Если нужно прикрепить PDF-методичку — отправляем её прямо в чат
        if send_pdf in CROPS:
            pdf_path = get_pdf_path(send_pdf)
            if pdf_path.exists():
                await message.answer_document(
                    FSInputFile(pdf_path),
                    caption=f"{crop_label(send_pdf)} — методичка",
                )

        # 4. Отправляем сам ответ (с кнопками подтверждения, если это запрос на завершение/пропуск)
        reply_markup = None
        if isinstance(ask_confirm, dict):
            a_type = ask_confirm.get("type")
            a_crop = ask_confirm.get("crop")
            if a_type in ("finish_course", "skip_step", "disable_reminders") and a_crop in CROPS:
                reply_markup = confirm_kb(a_type, a_crop)

        chunks = _split_text(reply)
        for i, chunk in enumerate(chunks):
            kb = reply_markup if i == len(chunks) - 1 else None
            await message.answer(chunk, reply_markup=kb, parse_mode=None)

    except Exception:
        logger.exception("Error in chat handler")
        await message.answer("Не удалось обработать запрос. Попробуйте повторить через минуту.")
