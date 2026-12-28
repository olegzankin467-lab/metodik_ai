# Telegram Bot — Помощник для упрощения жизни

Простой и масштабируемый Telegram-бот на **Python (aiogram 3)** с интеграцией **Google Gemini API**.

## Структура проекта

```text
tg-bot/
├── .env                  # Локальные секреты (НЕ коммитить в git!)
├── .env.example          # Шаблон переменных окружения
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── ARCHITECTURE.md       # Описание архитектуры
├── data/
│   └── docs/             # Сохранённые PDF-методички (огурцы, томаты, перцы)
└── app/
    ├── main.py           # Точка входа (polling)
    ├── config.py         # Конфигурация (pydantic-settings)
    ├── handlers/         # Обработчики команд и сообщений
    │   ├── start.py      # /start, /help
    │   └── chat.py       # Текстовые сообщения -> Gemini
    ├── services/         # Внешние сервисы и бизнес-логика
    │   └── gemini.py     # Обёртка над Google GenAI SDK
    └── keyboards/        # Клавиатуры (reply / inline)
```

## Быстрый старт

1. Создайте бота через `@BotFather` в Telegram и получите `TELEGRAM_BOT_TOKEN`.
2. Убедитесь, что в файле `.env` указаны `TELEGRAM_BOT_TOKEN` и `GEMINI_API_KEY`.
3. Установите зависимости и запустите бота:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   python -m app.main
   ```

Или через Docker:
```bash
docker compose up -d --build
```

## Подключение к GitHub

```bash
git remote add origin https://github.com/<your-username>/<your-repo>.git
git branch -M main
git push -u origin main
```
