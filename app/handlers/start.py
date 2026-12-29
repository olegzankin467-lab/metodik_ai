import logging

from aiogram import F, Router
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from app.config import settings
from app.keyboards.menus import HISTORY_BUTTON_TEXT, main_menu_kb
from app.services import db

router = Router(name="start")
logger = logging.getLogger(__name__)


def _history_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📜 Открыть историю запросов",
                    web_app=WebAppInfo(url=settings.web_app_url),
                )
            ]
        ]
    )


async def _send_history_button(message: Message, *, pin: bool = False) -> None:
    pinned = await message.answer(
        "📌 История ваших вопросов и ответов нейронки.\n"
        "Нажмите кнопку ниже — откроется мини-апп прямо в Telegram.",
        reply_markup=_history_kb(),
    )
    if pin:
        try:
            await message.bot.pin_chat_message(
                pinned.chat.id, pinned.message_id, disable_notification=True
            )
        except Exception:
            logger.exception("Could not pin Mini App message (button still sent)")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if message.from_user:
        db.ensure_user(message.from_user.id)

    await message.answer(
        "Здравствуйте. Это ваш спокойный и точный помощник по трём методичкам: "
        "<b>Огурцы</b>, <b>Томаты</b> и <b>Перцы</b>.\n\n"
        "Выберите культуру в меню ниже, чтобы познакомиться с курсом и начать вести график.\n"
        "В любой момент можно просто написать вопрос в чат — я помню все три методички и ваши заметки.\n\n"
        "📜 Все вопросы и ответы лежат в мини-аппе — кнопка <b>«История запросов»</b> "
        "всегда внизу экрана, ещё одна — у поля ввода.",
        reply_markup=main_menu_kb(),
    )

    # Pinned Mini App shortcut (best effort; entry also via menu button,
    # the reply-keyboard button and /miniapp)
    await _send_history_button(message, pin=True)


@router.message(F.text == HISTORY_BUTTON_TEXT)
async def open_history_app(message: Message) -> None:
    if message.from_user:
        db.ensure_user(message.from_user.id)
    await _send_history_button(message)


@router.message(Command("miniapp"))
async def cmd_miniapp(message: Message) -> None:
    if message.from_user:
        db.ensure_user(message.from_user.id)
    await _send_history_button(message)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>❓ Как пользоваться ботом</b>\n\n"
        "<b>Команды:</b>\n"
        "/plan — что и когда делать\n"
        "/history — что вы уже делали\n"
        "/shop — список покупок и препаратов\n"
        "/weather — погода для огорода\n"
        "/time — во сколько напоминать\n"
        "/reminders — включить/выключить напоминания\n"
        "/finish — закончить текущий курс\n"
        "/memory — что бот запомнил\n"
        "/miniapp — открыть историю запросов\n\n"
        "<b>Можно просто написать в чат:</b>\n"
        "• вопрос по огурцам, томатам или перцам;\n"
        "• что вы сделали («покормила огурцы»);\n"
        "• попросить методичку: «дай методичку по перцам».\n\n"
        "<b>Можно прислать:</b>\n"
        "• голосовое сообщение — бот поймёт;\n"
        "• фото растения — бот подскажет проблему и лечение.\n\n"
        "📜 История всех вопросов и ответов — кнопка <b>«История запросов»</b> "
        "внизу экрана, кнопка у поля ввода или команда /miniapp.",
        reply_markup=main_menu_kb(),
    )
