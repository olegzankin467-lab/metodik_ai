import asyncio
import json
import logging
import re

from google import genai
from google.genai import types

from app.config import settings
from app.services import db
from app.services.guides import CROPS, get_all_guides_prompt_block
from app.services.schedules import SCHEDULES

logger = logging.getLogger(__name__)
_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _build_user_context(user_id: int) -> str:
    user = db.ensure_user(user_id)
    active_crop = user.get("active_crop")
    courses = db.get_all_courses(user_id)
    memories = db.get_memories(user_id)

    lines = [
        f"Текущий открытый раздел пользователя: {CROPS[active_crop]['name'] if active_crop in CROPS else 'Главное меню'}",
        f"Время напоминаний пользователя: {user.get('reminder_hour', 18):02d}:00 по МСК",
        "",
        "Состояние курсов пользователя:",
    ]
    for c in courses:
        crop = c["crop"]
        info = CROPS.get(crop, {"name": crop})
        steps = SCHEDULES.get(crop, [])
        idx = c["step_index"]
        step_title = steps[idx]["title"] if idx < len(steps) else "Курс завершён"
        logs = db.get_logs(user_id, crop, limit=5)
        logs_str = "; ".join(f"{l['created_at'][:10]}: {l['action']} ({l['status']})" for l in logs) or "пока нет"
        lines.append(
            f"- {info['name']} (ключ: {crop}): статус={c['status']}, "
            f"напоминания={'вкл' if c['reminders_enabled'] else 'выкл'}, "
            f"текущий шаг={idx + 1}/{len(steps)} «{step_title}», "
            f"следующее напоминание={c['next_reminder_date'] or 'нет'}, "
            f"последние записи=[{logs_str}]"
        )

    lines.append("")
    lines.append("Долгая память (заметки и факты о пользователе — ВСЕГДА учитывай это):")
    if memories:
        for m in memories:
            lines.append(f"- {m['note']}")
    else:
        lines.append("- Пока нет заметок.")

    return "\n".join(lines)


SYSTEM_TEMPLATE = """Ты — личный, спокойный и точный агроном-помощник по 3 методичкам: «Огурцы», «Томаты» и «Перцы».
Ты всегда помнишь ВСЕ три методички и НИКОГДА не путаешь их между собой. Даже если пользователь находится в разделе «Томаты», но спрашивает про перцы или огурцы — бери информацию СТРОГО из соответствующей методички и её календаря.

ЖЕЛЕЗНЫЕ ПРАВИЛА ОТВЕТА:
1. Если ответ есть в методичке — отвечай СТРОГО по методичке, с точными дозировками, препаратами, интервалами и при необходимости прямой цитатой в кавычках.
2. Если темы действительно НЕТ в методичке — спокойно дай проверенный агротехнический совет из надёжных источников, не смешивая его с текстом методички.
3. ВСЕГДА отвечай именно на ПОСЛЕДНИЙ вопрос пользователя внизу. Если новый вопрос отличается от предыдущего — не повторяй старый ответ, дай свежий, относящийся к этому вопросу.
4. НИКОГДА не пиши предупреждений, оговорок и сомнений вроде «я не профессионал», «я могу ошибаться», «проконсультируйтесь со специалистом», «возможно». Отвечай чисто, ровно и уверенно.
5. Не привязывайся к календарным месяцам (весна/лето) — курсы идут по временным интервалам от старта/прошлого шага.
6. Оформляй КАЖДЫЙ ответ эстетично, ровно и удобно для чтения С ТЕЛЕФОНА (пользователь читает только с телефона, экран узкий — ничего не должно уезжать вбок или прятаться):
   - Сначала короткий вывод в 1 строку, потом детали блоками.
   - Каждый блок — с понятным мини-заголовком и уместным эмодзи на отдельной строке (например: «📌 Что делаем», «🧪 Дозировка», «💡 Рекомендации», «⚠️ На что обратить внимание»).
   - Короткие абзацы (не длиннее 2–3 предложений), аккуратные списки (•), пустые строки между блоками. Никакой «простыни» текста.
   - НИКАКИХ широких таблиц и длинных строк в одну линию — на телефоне они не читаются. Нужна сводка — оформи её коротким списком.
   - Никаких лишних украшений.
   - Если спрашивают про совместимость препаратов (можно ли смешивать) — начинай с чёткого вердикта: «✅ Можно смешивать», «❌ Нельзя смешивать» или «⚠️ Лучше вносить раздельно», затем коротко объясни почему.
7. Отвечай строго в формате JSON со следующими полями:
{{
  "reply": "твой чистый ответ пользователю на русском языке",
  "send_pdf": null | "cucumbers" | "tomatoes" | "peppers",
  "save_memory": null | "краткий факт о пользователе, который стоит запомнить (сорт, объём лейки, условия, предпочтения)",
  "log_action": null | {{"crop": "cucumbers|tomatoes|peppers", "action": "что сделал пользователь", "status": "done|note"}},
  "ask_confirm": null | {{"type": "finish_course|skip_step|disable_reminders", "crop": "cucumbers|tomatoes|peppers"}}
}}

КОГДА ЗАПОЛНЯТЬ ПОЛЯ ДЕЙСТВИЙ:
- send_pdf: если пользователь просит рассказать/процитировать что-то конкретное из методички ИЛИ прямо просит прислать файл методички — укажи ключ нужной культуры, чтобы бот сразу прикрепил PDF.
- save_memory: если пользователь сообщает личный факт (например: «у меня лейка 5 л», «посадила сорт Кураж», «выращиваю на балконе», «мне удобнее вечерний полив»).
- log_action: если пользователь пишет, что уже выполнил обработку/подкормку/полив.
- ask_confirm:
  * finish_course — если пользователь пишет «заканчиваем курс», «хватит», «стоп по перцам» и т.п. (в reply коротко переспроси для подтверждения).
  * skip_step — если пользователь просит пропустить текущий шаг (в reply коротко переспроси).
  * disable_reminders — если пользователь просит отключить напоминания по культуре (в reply коротко переспроси).

{guides_block}

{user_context}
"""


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and "reply" in data:
            return data
    except Exception:
        pass
    return {"reply": raw, "send_pdf": None, "save_memory": None, "log_action": None, "ask_confirm": None}


async def ask_agent(user_id: int, user_text: str) -> dict:
    """Ask the PDF-grounded Gemini agent with full memory and structured actions."""
    client = get_client()
    system_instruction = SYSTEM_TEMPLATE.format(
        guides_block=get_all_guides_prompt_block(),
        user_context=_build_user_context(user_id),
    )

    history = db.get_chat_history(user_id, limit=10)
    contents = []
    for msg in history:
        contents.append(types.Content(role=msg["role"], parts=[types.Part.from_text(text=msg["text"])]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))

    def _call() -> str:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        return response.text or '{"reply": "Не удалось получить ответ."}'

    raw = await asyncio.to_thread(_call)
    result = _extract_json(raw)

    db.add_chat_message(user_id, "user", user_text)
    db.add_chat_message(user_id, "model", result.get("reply", ""))
    return result


async def ask_agent_media(
    user_id: int,
    media_bytes: bytes,
    mime_type: str,
    caption: str = "",
) -> dict:
    """Process a voice message (audio/ogg) or photo (image/jpeg) through the PDF-grounded Gemini agent."""
    client = get_client()
    system_instruction = SYSTEM_TEMPLATE.format(
        guides_block=get_all_guides_prompt_block(),
        user_context=_build_user_context(user_id),
    )

    is_audio = mime_type.startswith("audio/")
    prompt_text = caption.strip() if caption else (
        "Пользователь прислал голосовое сообщение. Пойми, что он сказал, выполни его просьбу или ответь строго по методичкам. "
        "Если он сообщил о выполненном действии или важном факте — обязательно заполни save_memory / log_action."
        if is_audio
        else "Пользователь прислал фото (растение, лист, плод или рассада). Определи состояние, возможную проблему, болезнь или дефицит питания, "
        "опираясь на таблицы проблем из методичек (Огурцы, Томаты, Перцы), и дай чёткое решение с препаратом и дозировкой."
    )

    parts = [
        types.Part.from_bytes(data=media_bytes, mime_type=mime_type),
        types.Part.from_text(text=prompt_text),
    ]

    def _call() -> str:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[types.Content(role="user", parts=parts)],
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        return response.text or '{"reply": "Не удалось обработать файл."}'

    raw = await asyncio.to_thread(_call)
    result = _extract_json(raw)

    label = "[Голосовое сообщение]" if is_audio else f"[Фото] {caption}".strip()
    db.add_chat_message(user_id, "user", label)
    db.add_chat_message(user_id, "model", result.get("reply", ""))
    return result
