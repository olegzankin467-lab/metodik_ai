from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from app.keyboards.menus import main_menu_kb
from app.services import db

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if message.from_user:
        db.ensure_user(message.from_user.id)
    await message.answer(
        "Добро пожаловать. Это ваш помощник по методичкам: <b>Огурцы</b>, <b>Томаты</b> и <b>Перцы</b>.\n\n"
        "Выберите раздел ниже, чтобы запустить курс и получать напоминания, или просто напишите любой вопрос в чат.",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>Как пользоваться:</b>\n"
        "• Выберите культуру в меню — у каждой свой курс, график и напоминания.\n"
        "• Настройте удобное время в разделе «Время напоминаний».\n"
        "• Пишите любые вопросы прямо в чат: бот помнит все 3 методички, ваши заметки и историю.\n"
        "• Можно писать просто: «пришли методичку по томатам», «запомни, что лейка 5 л» или «заканчиваем курс по перцам».",
        reply_markup=main_menu_kb(),
    )
