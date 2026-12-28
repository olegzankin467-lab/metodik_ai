from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.services.guides import CROPS


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🥒 Огурцы"),
                KeyboardButton(text="🍅 Томаты"),
                KeyboardButton(text="🌶 Перцы"),
            ],
            [
                KeyboardButton(text="⏰ Время напоминаний"),
                KeyboardButton(text="📝 Моя память"),
            ],
        ],
        resize_keyboard=True,
    )


def crop_menu_kb(crop: str, course: dict) -> InlineKeyboardMarkup:
    status = course["status"]
    rem_on = bool(course["reminders_enabled"])
    buttons = []

    if status == "active":
        buttons.append([InlineKeyboardButton(text="📋 График и текущий шаг", callback_data=f"plan:{crop}")])
        buttons.append([InlineKeyboardButton(text="✅ Отметить выполненное", callback_data=f"done:{crop}")])
        buttons.append([InlineKeyboardButton(text="⏭ Пропустить текущий шаг", callback_data=f"skip_ask:{crop}")])
        buttons.append([
            InlineKeyboardButton(
                text=f"🔔 Напоминания: {'Вкл' if rem_on else 'Выкл'}",
                callback_data=f"rem_toggle:{crop}",
            )
        ])
        buttons.append([InlineKeyboardButton(text="⏹ Завершить курс", callback_data=f"finish_ask:{crop}")])
    else:
        label = "▶️ Начать курс заново" if status == "finished" else "▶️ Начать курс"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"start_course:{crop}")])
        buttons.append([InlineKeyboardButton(text="📋 Посмотреть график", callback_data=f"plan:{crop}")])

    buttons.append([InlineKeyboardButton(text="📄 Получить PDF методичку", callback_data=f"pdf:{crop}")])
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reminder_kb(crop: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Выполнено", callback_data=f"done:{crop}"),
                InlineKeyboardButton(text="⏭ Пропустить", callback_data=f"skip_ask:{crop}"),
            ],
            [
                InlineKeyboardButton(text="🔕 Отключить по этой культуре", callback_data=f"rem_off_ask:{crop}"),
            ],
        ]
    )


def confirm_kb(action_type: str, crop: str) -> InlineKeyboardMarkup:
    labels = {
        "skip_step": "Да, пропустить",
        "finish_course": "Да, завершить курс",
        "disable_reminders": "Да, отключить",
    }
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=labels.get(action_type, "Да"),
                    callback_data=f"confirm:{action_type}:{crop}",
                ),
                InlineKeyboardButton(text="Отмена", callback_data=f"cancel:{crop}"),
            ]
        ]
    )


def time_picker_kb(current_hour: int) -> InlineKeyboardMarkup:
    hours = [9, 12, 15, 18, 20]
    row = []
    for h in hours:
        mark = " ✓" if h == current_hour else ""
        row.append(InlineKeyboardButton(text=f"{h:02d}:00{mark}", callback_data=f"set_hour:{h}"))
    return InlineKeyboardMarkup(inline_keyboard=[row[:3], row[3:]])


def crop_label(crop: str) -> str:
    info = CROPS.get(crop)
    return f"{info['emoji']} {info['name']}" if info else crop
