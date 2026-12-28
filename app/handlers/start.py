from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Привет! Я твой помощник для упрощения жизни.\n"
        "Напиши мне любой вопрос — я постараюсь помочь.\n\n"
        "Команды:\n"
        "/help — справка"
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Просто отправь текстовое сообщение, и я отвечу с помощью Gemini.\n"
        "В будущем здесь появятся работа с методичками и дополнительные модули."
    )
