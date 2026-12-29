from pydantic_settings import BaseSettings, SettingsConfigDict

# Live Railway URL of this bot's Mini App (chat history). Used automatically
# as the fallback when WEBAPP_URL is not set in the environment, so the
# Mini App entry buttons always appear in Telegram.
DEFAULT_WEBAPP_URL = "https://metodikai-production.up.railway.app"


class Settings(BaseSettings):
    telegram_bot_token: str
    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash-lite"
    webapp_url: str = ""
    log_level: str = "INFO"

    @property
    def web_app_url(self) -> str:
        return (self.webapp_url or DEFAULT_WEBAPP_URL).rstrip("/")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
