import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, Message

from app.keyboards.menus import confirm_kb, crop_label, crop_menu_kb, main_menu_kb, time_picker_kb
from app.services import db
from app.services.guides import CROPS, get_pdf_path
from app.services.schedules import SCHEDULES

router = Router(name="crops")
logger = logging.getLogger(__name__)

CROP_BUTTONS = {
    "🥒 Огурцы": "cucumbers",
    "🍅 Томаты": "tomatoes",
    "🌶 Перцы": "peppers",
}


def _crop_summary_text(user_id: int, crop: str) -> str:
    course = db.get_course(user_id, crop)
    steps = SCHEDULES[crop]
    status_map = {
        "inactive": "не начат",
        "active": "активен",
        "finished": "завершён",
    }
    status_str = status_map.get(course["status"], course["status"])
    rem_str = "включены" if course["reminders_enabled"] else "выключены"
    idx = course["step_index"]

    lines = [
        f"<b>{crop_label(crop)}</b>",
        f"Статус курса: {status_str}",
        f"Напоминания: {rem_str}",
    ]
    if course["status"] == "active" and idx < len(steps):
        lines.append(f"Текущий шаг ({idx + 1}/{len(steps)}): <b>{steps[idx]['title']}</b>")
        if course["next_reminder_date"]:
            lines.append(f"Ближайшее напоминание: {course['next_reminder_date']}")
    return "\n".join(lines)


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


@router.message(F.text == "⏰ Время напоминаний")
async def open_time_picker(message: Message) -> None:
    if not message.from_user:
        return
    user = db.ensure_user(message.from_user.id)
    hour = user.get("reminder_hour", 18)
    await message.answer(
        f"Сейчас напоминания приходят в <b>{hour:02d}:00 по МСК</b> (на следующий день).\n"
        "Выберите удобное время:",
        reply_markup=time_picker_kb(hour),
    )


@router.message(F.text == "📝 Моя память")
async def open_memory(message: Message) -> None:
    if not message.from_user:
        return
    memories = db.get_memories(message.from_user.id, limit=20)
    if not memories:
        await message.answer(
            "Заметок пока нет. Всё важное, что вы пишете в чат (сорт, объём лейки, условия), я сохраняю автоматически."
        )
        return
    lines = ["<b>Что я запомнил о вашем огороде:</b>"]
    for m in reversed(memories):
        lines.append(f"• {m['note']}")
    await message.answer("\n".join(lines))


@router.callback_query(F.data == "back_main")
async def cb_back_main(cb: CallbackQuery) -> None:
    if cb.from_user:
        db.set_active_crop(cb.from_user.id, None)
    await cb.message.edit_text("Главное меню. Выберите раздел на клавиатуре ниже.")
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
    course = db.start_course(cb.from_user.id, crop, reset=True)
    user = db.ensure_user(cb.from_user.id)
    step = SCHEDULES[crop][0]
    await cb.message.edit_text(
        f"{crop_label(crop)} — курс запущен.\n\n"
        f"Первый шаг: <b>{step['title']}</b>\n"
        f"{step['description']}\n\n"
        f"Напоминания будут приходить в {user['reminder_hour']:02d}:00 по МСК.",
        reply_markup=crop_menu_kb(crop, course),
    )
    await cb.answer("Курс начат")


@router.callback_query(F.data.startswith("plan:"))
async def cb_plan(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    course = db.get_course(cb.from_user.id, crop)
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
    await cb.message.edit_text("\n".join(lines), reply_markup=crop_menu_kb(crop, course))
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
            f"Напомню ориентировочно {updated['next_reminder_date']}."
        )
    else:
        db.finish_course(user_id, crop)
        updated = db.get_course(user_id, crop)
        text = f"Записано: <b>{done_title}</b>.\nВсе основные этапы курса {crop_label(crop)} пройдены."

    await cb.message.edit_text(text, reply_markup=crop_menu_kb(crop, updated))
    await cb.answer("Отмечено как выполнено")


@router.callback_query(F.data.startswith("rem_toggle:"))
async def cb_rem_toggle(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    user_id = cb.from_user.id
    enabled = db.toggle_reminders(user_id, crop)
    course = db.get_course(user_id, crop)
    await cb.message.edit_text(
        _crop_summary_text(user_id, crop),
        reply_markup=crop_menu_kb(crop, course),
    )
    await cb.answer("Напоминания включены" if enabled else "Напоминания отключены")


@router.callback_query(F.data.startswith("skip_ask:"))
async def cb_skip_ask(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    await cb.message.edit_text(
        f"Точно пропустить текущий шаг по культуре {crop_label(crop)}?",
        reply_markup=confirm_kb("skip_step", crop),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("finish_ask:"))
async def cb_finish_ask(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    await cb.message.edit_text(
        f"Точно завершить курс {crop_label(crop)}? Напоминания перестанут приходить, пока вы снова не запустите курс.",
        reply_markup=confirm_kb("finish_course", crop),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("rem_off_ask:"))
async def cb_rem_off_ask(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    await cb.message.edit_text(
        f"Отключить напоминания по культуре {crop_label(crop)}?",
        reply_markup=confirm_kb("disable_reminders", crop),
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
            f"Шаг пропущен.\n\n{_crop_summary_text(user_id, crop)}",
            reply_markup=crop_menu_kb(crop, updated),
        )
        await cb.answer("Шаг пропущен")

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
        await cb.answer("Напоминания отключены")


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


@router.callback_query(F.data.startswith("pdf:"))
async def cb_send_pdf(cb: CallbackQuery) -> None:
    crop = cb.data.split(":")[1]
    pdf_path = get_pdf_path(crop)
    if pdf_path.exists():
        await cb.message.answer_document(
            FSInputFile(pdf_path),
            caption=f"{crop_label(crop)} — официальная методичка",
        )
        await cb.answer("Отправляю файл")
    else:
        await cb.answer("Файл не найден", show_alert=True)
