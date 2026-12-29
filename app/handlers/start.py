from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings
from app.keyboards.menus import main_menu_kb
from app.services import db

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if message.from_user:
        db.ensure_user(message.from_user.id)

    await message.answer(
        "Здравствуйте. Это ваш спокойный и точный помощник по трём методичкам: "
        "<b>Огурцы</b>, <b>Томаты</b> и <b>Перцы</b>.\n\n"
        "Выберите культуру ниже, чтобы познакомиться с курсом и начать вести график.\n"
        "В любой момент можно просто написать вопрос в чат — я помню все три методички и ваши заметки.",
        reply_markup=main_menu_kb(),
    )

    # Pin a Mini App shortcut when a Web App URL is configured (BotFather-registered)
    if settings.webapp_url:
        pin_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="📜 Открыть историю запросов",
                        web_app=WebAppInfo(url=settings.webapp_url),
                    )
                ]
            ]
        )
        pinned = await message.answer(
            "📌 Здесь всегда доступна история ваших вопросов и ответов нейронки. "
            "Открывайте по кнопке ниже — сообщение закреплено.",
            reply_markup=pin_kb,
        )
        try:
            await message.bot.pin_chat_message(
                pinned.chat.id, pinned.message_id, disable_notification=True
            )
        except Exception:
            pass


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>Команды:</b>\n"
        "/plan — график текущей культуры\n"
        "/time — настроить время напоминаний (МСК)\n"
        "/reminders — вкл/выкл напоминания по текущей культуре\n"
        "/finish — завершить текущий курс\n"
        "/memory — посмотреть, что я запомнил\n\n"
        "Чтобы получить PDF-методичку — просто попросите в чате, например: «дай методичку по перцам».",
        reply_markup=main_menu_kb(),
    )
