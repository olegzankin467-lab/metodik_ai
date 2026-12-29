from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.config import settings
from app.services.guides import CROPS

HISTORY_BUTTON_TEXT = "📜 История запросов"


def main_menu_kb() -> ReplyKeyboardMarkup:
    # Phone-first: each button is its own full-width row — big, easy to tap,
    # never squeezed/truncated on a narrow screen. The history row is the
    # always-visible entry point to the Mini App.
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🥒 Огурцы")],
            [KeyboardButton(text="🍅 Томаты")],
            [KeyboardButton(text="🌶 Перцы")],
            # Opens the Mini App directly; inside it, messages sync with this chat.
            [KeyboardButton(text=HISTORY_BUTTON_TEXT, web_app=WebAppInfo(url=settings.web_app_url))],
        ],
        resize_keyboard=True,
        input_field_placeholder="Напишите вопрос или выберите кнопку ниже",
    )


def crop_menu_kb(crop: str, course: dict) -> InlineKeyboardMarkup:
    status = course["status"]

    if status == "inactive":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="▶️ Приступить к курсу", callback_data=f"start_course:{crop}")],
            ]
        )

    if status == "finished":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="▶️ Продолжить старый курс", callback_data=f"resume_course:{crop}")],
                [InlineKeyboardButton(text="🔄 Начать новый курс", callback_data=f"start_course:{crop}")],
            ]
        )

    # Active course: clean, minimal — phone-first stacked full-width buttons.
    # "Закончить курс" stays last, separated from the everyday actions.
    rows = [
        [InlineKeyboardButton(text="✅ Выполнено", callback_data=f"done:{crop}")],
        [InlineKeyboardButton(text="⏭ Пропустить этап", callback_data=f"skip_ask:{crop}")],
        [InlineKeyboardButton(text="🔎 Подробнее", callback_data=f"details:{crop}")],
    ]
    if course.get("step_index", 0) > 0:
        rows.append([
            InlineKeyboardButton(text="⬅️ Предыдущий этап", callback_data=f"back_step:{crop}"),
        ])
    rows.append([
        InlineKeyboardButton(text="⏹ Закончить курс", callback_data=f"finish_ask1:{crop}"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reminder_kb(crop: str) -> InlineKeyboardMarkup:
    # Phone-first stacked buttons: full width, impossible to miss-tap.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выполнено", callback_data=f"done:{crop}")],
            [InlineKeyboardButton(text="⏭ Пропустить этап", callback_data=f"skip_ask:{crop}")],
            [InlineKeyboardButton(text="🔎 Подробнее", callback_data=f"details:{crop}")],
        ]
    )


def confirm_kb(action_type: str, crop: str) -> InlineKeyboardMarkup:
    labels = {
        "skip_step": "Да, пропустить",
        "finish_course": "Да, завершить курс",
        "disable_reminders": "Да, отключить",
    }
    # Stacked full-width buttons so confirm/cancel can't be mis-tapped.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=labels.get(action_type, "Да"),
                    callback_data=f"confirm:{action_type}:{crop}",
                )
            ],
            [InlineKeyboardButton(text="Отмена", callback_data=f"cancel:{crop}")],
        ]
    )


def time_picker_kb(current_hour: int) -> InlineKeyboardMarkup:
    hours = [9, 12, 15, 18, 20]
    row = []
    for h in hours:
        mark = " ✓" if h == current_hour else ""
        row.append(InlineKeyboardButton(text=f"{h:02d}:00{mark}", callback_data=f"set_hour:{h}"))
    # Two per row on phones: each time button stays wide and easy to tap.
    return InlineKeyboardMarkup(inline_keyboard=[row[:2], row[2:4], row[4:]])


def collapse_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔼 Свернуть рекомендацию", callback_data="collapse_details")]
        ]
    )


def crop_label(crop: str) -> str:
    info = CROPS.get(crop)
    return f"{info['emoji']} {info['name']}" if info else crop
