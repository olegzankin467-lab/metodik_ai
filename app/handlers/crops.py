import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.keyboards.menus import confirm_kb, crop_label, crop_menu_kb, time_picker_kb
from app.services import db
from app.services.gemini import ask_agent
from app.services.schedules import SCHEDULES
from app.services.weather import get_weather_text

router = Router(name="crops")
logger = logging.getLogger(__name__)

CROP_BUTTONS = {
    "🥒 Огурцы": "cucumbers",
    "🍅 Томаты": "tomatoes",
    "🌶 Перцы": "peppers",
}

CROP_INTROS = {
    "cucumbers": (
        "<b>🥒 Огурцы — курс по методичке</b>\n\n"
        "Внутри: подбор гибридов, посев и защита рассады (Превикур Энерджи), "
        "три стартовые подкормки, обработка перед высадкой, питание на этапе плодоношения "
        "и биопрофилактика болезней.\n\n"
        "График идёт по интервалам от старта — без привязки к месяцам."
    ),
    "tomatoes": (
        "<b>🍅 Томаты — курс по методичке</b>\n\n"
        "Внутри: посев и профилактика чёрной ножки, пикировка с антистрессом, "
        "подкормки (кальций, фосфор/калий и ежемесячный магний), "
        "обработка ХОМ перед высадкой и закаливание.\n\n"
        "График идёт по интервалам от старта — без привязки к месяцам."
    ),
    "peppers": (
        "<b>🌶 Перцы — курс по методичке</b>\n\n"
        "Внутри: стратификация и посев без лишней пикировки, трёхэтапная защита "
        "Превикур Энерджи, стартовые подкормки, температурный режим и ориентиры "
        "по технической и биологической зрелости.\n\n"
        "График идёт по интервалам от старта — без привязки к месяцам."
    ),
}


def _crop_summary_text(user_id: int, crop: str) -> str:
    course = db.get_course(user_id, crop)
    steps = SCHEDULES[crop]

    if course["status"] == "inactive":
        return CROP_INTROS[crop]

    if course["status"] == "finished":
        idx = course["step_index"]
        return (
            f"<b>{crop_label(crop)}</b>\n"
            f"Курс был остановлен на шаге {min(idx + 1, len(steps))} из {len(steps)}.\n\n"
            "Можно продолжить с того же места — я напомню, что уже сделано и что делать дальше — "
            "или начать курс заново."
        )

    rem_str = "включены" if course["reminders_enabled"] else "выключены"
    idx = course["step_index"]
    lines = [
        f"<b>{crop_label(crop)}</b>",
        "Статус курса: активен",
        f"Напоминания: {rem_str}",
    ]
    if idx < len(steps):
        lines.append(f"Текущий шаг ({idx + 1}/{len(steps)}): <b>{steps[idx]['title']}</b>")
        if course["next_reminder_date"]:
            lines.append(f"Ближайшее напоминание: {course['next_reminder_date']}")
    return "\n".join(lines)


def _get_active_or_default_crop(user_id: int) -> str | None:
    user = db.ensure_user(user_id)
    return user.get("active_crop")


def _active_card_text(user_id: int, crop: str, course: dict) -> str:
    steps = SCHEDULES[crop]
    idx = course["step_index"]
    step = steps[idx]
    hour = db.ensure_user(user_id).get("reminder_hour", 18)
    return (
        f"<b>{crop_label(crop)} · Этап {idx + 1}/{len(steps)}</b>\n\n"
        f"📍 <b>{step['title']}</b>\n"
        f"📌 {step['description']}\n\n"
        f"⏰ Напоминания в {hour:02d}:00 МСК"
    )


@router.message(F.text.in_(CROP_BUTTONS.keys()))
async def open_crop_menu(message: Message) -> None:
    if not message.from_user or not message.text:
        return
    crop = CROP_BUTTONS[message.text]
    user_id = message.from_user.id
    db.set_active_crop(user_id, crop)
    course = db.get_course(user_id, crop)
    await message.answer(
        _crop_summary_text(user_id, crop),
        reply_markup=crop_menu_kb(crop, course),
    )


# --- Slash commands ---

@router.message(Command("time"))
async def cmd_time(message: Message) -> None:
    if not message.from_user:
        return
    user = db.ensure_user(message.from_user.id)
    hour = user.get("reminder_hour", 18)
    await message.answer(
        f"Сейчас напоминания приходят в <b>{hour:02d}:00 по МСК</b> (на следующий день).\n"
        "Выберите удобное время:",
        reply_markup=time_picker_kb(hour),
    )


@router.message(Command("memory"))
async def cmd_memory(message: Message) -> None:
    if not message.from_user:
        return
    memories = db.get_memories(message.from_user.id, limit=20)
    if not memories:
        await message.answer(
            "Заметок пока нет. Всё важное, что вы делаете или сообщаете в чате, я запоминаю автоматически."
        )
        return
    lines = ["<b>📝 Что я запомнил:</b>\n"]
    for m in reversed(memories):
        lines.append(f"• {m['note']}")
    await message.answer("\n".join(lines))


@router.message(Command("weather"))
async def cmd_weather(message: Message) -> None:
    if not message.from_user or not message.text:
        return
    user_id = message.from_user.id
    parts = message.text.split(maxsplit=1)
    if len(parts) > 1 and parts[1].strip():
        city = parts[1].strip()
        db.set_city(user_id, city)
    else:
        user = db.ensure_user(user_id)
        city = user.get("city")
        if not city:
            await message.answer(
                "<b>☀️ Погода для огорода</b>\n\n"
                "Укажите город, село или деревню (можно с областью), например:\n"
                "<code>/weather село Новая Усмань, Воронежская область</code>\n\n"
                "Я запомню место и буду показывать прогноз с рекомендациями для полива и обработок."
            )
            return
    try:
        card = await get_weather_text(city)
        await message.answer(card)
    except Exception:
        logger.exception("Weather fetch failed")
        await message.answer("Не удалось получить прогноз погоды. Попробуйте чуть позже.")


@router.message(Command("shop"))
async def cmd_shop(message: Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    active_courses = [c for c in db.get_all_courses(user_id) if c["status"] == "active"]
    if not active_courses:
        await message.answer(
            "<b>🧪 Аптечка огородника</b>\n\n"
            "Сейчас нет активных курсов. Запустите курс по Огурцам, Томатам или Перцам — "
            "и я соберу точный список препаратов для ближайших этапов."
        )
        return

    wait_msg = await message.answer("Собираю список препаратов по вашим активным курсам...")
    try:
        prompt = (
            "Составь аккуратный и короткий список покупок (препараты и удобрения) строго по методичкам "
            "для ближайших 2–3 этапов ВСЕХ моих активных курсов. "
            "Сгруппируй по категориям с эмодзи (Защита, Подкормки, Уход), без лишней воды."
        )
        result = await ask_agent(user_id, prompt)
        await wait_msg.edit_text(result.get("reply", ""), parse_mode=None)
    except Exception:
        logger.exception("Shop list failed")
        await wait_msg.edit_text("Не удалось составить список. Попробуйте ещё раз.")


@router.message(Command("history"))
async def cmd_history(message: Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    crop = _get_active_or_default_crop(user_id)
    if not crop:
        await message.answer("Сначала выберите культуру в меню: Огурцы, Томаты или Перцы.")
        return
    logs = db.get_logs(user_id, crop, limit=15)
    if not logs:
        await message.answer(
            f"<b>📜 История — {crop_label(crop)}</b>\n\n"
            "Пока записей нет. Отмечайте выполненные этапы или пишите в чат, что сделали — "
            "всё аккуратно сохранится здесь."
        )
        return

    status_icon = {"done": "✅", "skipped": "⏭", "note": "📝"}
    lines = [f"<b>📜 История — {crop_label(crop)}</b>\n"]
    for log in logs:
        date_str = log["created_at"][:10]
        icon = status_icon.get(log["status"], "•")
        lines.append(f"{icon} <b>{date_str}</b> — {log['action']}")
    await message.answer("\n".join(lines))


@router.message(Command("plan"))
async def cmd_plan(message: Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    crop = _get_active_or_default_crop(user_id)
    if not crop:
        await message.answer("Сначала выберите культуру в меню: Огурцы, Томаты или Перцы.")
        return
    course = db.get_course(user_id, crop)
    steps = SCHEDULES[crop]
    lines = [f"<b>{crop_label(crop)} — интервальный график</b>\n"]
    for i, s in enumerate(steps):
        if i < course["step_index"] and course["status"] != "inactive":
            mark = "✓"
        elif i == course["step_index"] and course["status"] == "active":
            mark = "→"
        else:
            mark = "·"
        interval = "старт" if s["interval_days"] == 0 else f"+{s['interval_days']} дн."
        lines.append(f"{mark} <b>{i + 1}. {s['title']}</b> ({interval})")
    await message.answer("\n".join(lines))


@router.message(Command("reminders"))
async def cmd_reminders(message: Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    crop = _get_active_or_default_crop(user_id)
    if not crop:
        await message.answer("Сначала выберите культуру в меню: Огурцы, Томаты или Перцы.")
        return
    enabled = db.toggle_reminders(user_id, crop)
    state = "включены" if enabled else "выключены"
    await message.answer(f"Напоминания для {crop_label(crop)}: <b>{state}</b>.")


@router.message(Command("finish"))
async def cmd_finish(message: Message) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    crop = _get_active_or_default_crop(user_id)
    if not crop:
        await message.answer("Сначала выберите культуру в меню: Огурцы, Томаты или Перцы.")
        return
    await message.answer(
        f"Точно завершить курс {crop_label(crop)}? Напоминания остановятся.",
        reply_markup=confirm_kb("finish_course", crop),
    )


# --- Inline Callbacks ---

@router.callback_query(F.data == "open_time")
async def cb_open_time(cb: CallbackQuery) -> None:
    user = db.ensure_user(cb.from_user.id)
    hour = user.get("reminder_hour", 18)
    await cb.message.answer(
        f"Сейчас напоминания приходят в <b>{hour:02d}:00 по МСК</b> (на следующий день).\n"
        "Выберите удобное время:",
        reply_markup=time_picker_kb(hour),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("set_hour:"))
async def cb_set_hour(cb: CallbackQuery) -> None:
    hour = int(cb.data.split(":")[1])
    db.set_reminder_hour(cb.from_user.id, hour)
    await cb.message.edit_text(
        f"Готово. Напоминания будут приходить в <b>{hour:02d}:00 по МСК</b> (на следующий день).",
        reply_markup=time_picker_kb(hour),
    )
    await cb.answer("Время сохранено")


@router.callback_query(F.data.startswith("start_course:"))
async def cb_start_course(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.start_course(user_id, crop, reset=True)
    await cb.message.edit_text(
        _active_card_text(user_id, crop, course),
        reply_markup=crop_menu_kb(crop, course),
    )
    await cb.answer("Курс начат")


@router.callback_query(F.data.startswith("resume_course:"))
async def cb_resume_course(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.start_course(user_id, crop, reset=False)
    await cb.message.edit_text(
        _crop_summary_text(user_id, crop),
        reply_markup=crop_menu_kb(crop, course),
    )
    await cb.answer("Курс продолжен")

    # Gemini автоматически вводит пользователя в курс дела
    try:
        prompt = (
            f"Я только что возобновил(а) старый курс по культуре {crop_label(crop)}. "
            "Коротко и понятно напомни: что я уже делал(а) по журналу и памяти, "
            "на каком шаге мы остановились и что пора сделать сейчас по методичке."
        )
        result = await ask_agent(user_id, prompt)
        await cb.message.answer(result.get("reply", ""), parse_mode=None)
    except Exception:
        logger.exception("Failed to generate resume recap")


@router.callback_query(F.data.startswith("details:"))
async def cb_details(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.get_course(user_id, crop)
    steps = SCHEDULES[crop]
    idx = course["step_index"]
    if idx >= len(steps):
        await cb.answer("Все этапы уже пройдены")
        return

    step = steps[idx]
    await cb.answer("Готовлю подробный разбор...")
    try:
        prompt = (
            f"Подробно распиши по методичке {crop_label(crop)} текущий этап: «{step['title']}». "
            "Сформируй ответ объёмом примерно 70 слов (не больше). Добавь дополнительные рекомендации и уточнения: "
            "точные дозировки, как правильно разводить и применять, на что обратить внимание и чего избегать. "
            "Оформи аккуратно с мини-заголовками и эмодзи (📌 Что делаем, 🧪 Дозировка, 💡 Рекомендации, ⚠️ На что обратить внимание), "
            "списками и пустыми строками между блоками."
        )
        result = await ask_agent(user_id, prompt)
        collapse_kb = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(text="🔼 Свернуть рекомендацию", callback_data="collapse_details")
            ]]
        )
        await cb.message.answer(
            result.get("reply", ""),
            reply_markup=collapse_kb,
            parse_mode=None,
        )
    except Exception:
        logger.exception("Failed to generate step details")
        collapse_kb = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(text="🔼 Свернуть рекомендацию", callback_data="collapse_details")
            ]]
        )
        await cb.message.answer(
            f"<b>{step['title']}</b>\n\n{step['description']}\n\n{step['tip']}",
            reply_markup=collapse_kb,
        )


@router.callback_query(F.data == "collapse_details")
async def cb_collapse_details(cb: CallbackQuery) -> None:
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.answer()


@router.callback_query(F.data.startswith("done:"))
async def cb_done(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.get_course(user_id, crop)
    steps = SCHEDULES[crop]
    idx = course["step_index"]
    if idx >= len(steps):
        await cb.answer("Все шаги уже выполнены")
        return

    done_title = steps[idx]["title"]
    next_interval = steps[idx + 1]["interval_days"] if idx + 1 < len(steps) else 30
    db.advance_step(user_id, crop, next_interval, done_title, "done")
    updated = db.get_course(user_id, crop)

    if idx + 1 < len(steps):
        next_step = steps[idx + 1]
        text = (
            f"Записано: <b>{done_title}</b>.\n\n"
            f"Следующий шаг ({idx + 2}/{len(steps)}): <b>{next_step['title']}</b>\n"
            f"Ближайшее напоминание: {updated['next_reminder_date']}"
        )
    else:
        db.finish_course(user_id, crop)
        updated = db.get_course(user_id, crop)
        text = f"Записано: <b>{done_title}</b>.\nВсе основные этапы курса {crop_label(crop)} пройдены."

    await cb.message.edit_text(text, reply_markup=crop_menu_kb(crop, updated))
    await cb.answer("Выполнено")


@router.callback_query(F.data.startswith("back_step:"))
async def cb_back_step(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.get_course(user_id, crop)
    if course["step_index"] <= 0:
        await cb.answer("Это самый первый этап")
        return
    db.go_back_step(user_id, crop)
    updated = db.get_course(user_id, crop)
    await cb.message.edit_text(
        _active_card_text(user_id, crop, updated),
        reply_markup=crop_menu_kb(crop, updated),
    )
    await cb.answer("Вернулись к прошлому этапу")


@router.callback_query(F.data.startswith("skip_ask:"))
async def cb_skip_ask(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    await cb.message.edit_text(
        f"Точно пропустить текущий этап по культуре {crop_label(crop)}?",
        reply_markup=confirm_kb("skip_step", crop),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("finish_ask1:"))
async def cb_finish_ask1(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Да, закончить", callback_data=f"finish_ask2:{crop}"),
                InlineKeyboardButton(text="Отмена", callback_data=f"cancel:{crop}"),
            ]
        ]
    )
    await cb.message.edit_text(
        f"Вы точно хотите закончить курс {crop_label(crop)}?\n"
        "Напоминания по этой культуре перестанут приходить.",
        reply_markup=kb,
    )
    await cb.answer()


@router.callback_query(F.data.startswith("finish_ask2:"))
async def cb_finish_ask2(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    await cb.message.edit_text(
        f"⚠️ <b>Подтвердите ещё раз</b>\n\n"
        f"Точно завершить курс {crop_label(crop)}? (Позже его можно будет продолжить с этого же места.)",
        reply_markup=confirm_kb("finish_course", crop),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("confirm:"))
async def cb_confirm(cb: CallbackQuery) -> None:
    _, action_type, crop = cb.data.split(":")
    user_id = cb.from_user.id

    if action_type == "skip_step":
        course = db.get_course(user_id, crop)
        steps = SCHEDULES[crop]
        idx = course["step_index"]
        if idx < len(steps):
            skipped_title = steps[idx]["title"]
            next_interval = steps[idx + 1]["interval_days"] if idx + 1 < len(steps) else 30
            db.advance_step(user_id, crop, next_interval, skipped_title, "skipped")
        updated = db.get_course(user_id, crop)
        await cb.message.edit_text(
            f"Этап пропущен.\n\n{_crop_summary_text(user_id, crop)}",
            reply_markup=crop_menu_kb(crop, updated),
        )
        await cb.answer("Пропущено")

    elif action_type == "finish_course":
        db.finish_course(user_id, crop)
        updated = db.get_course(user_id, crop)
        await cb.message.edit_text(
            f"Курс {crop_label(crop)} завершён. Уведомления остановлены.",
            reply_markup=crop_menu_kb(crop, updated),
        )
        await cb.answer("Курс завершён")

    elif action_type == "disable_reminders":
        db.toggle_reminders(user_id, crop, enabled=False)
        updated = db.get_course(user_id, crop)
        await cb.message.edit_text(
            f"Напоминания по {crop_label(crop)} отключены.\n\n{_crop_summary_text(user_id, crop)}",
            reply_markup=crop_menu_kb(crop, updated),
        )
        await cb.answer("Отключено")


@router.callback_query(F.data.startswith("cancel:"))
async def cb_cancel(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    course = db.get_course(user_id, crop)
    await cb.message.edit_text(
        _crop_summary_text(user_id, crop),
        reply_markup=crop_menu_kb(crop, course),
    )
    await cb.answer("Отменено")
