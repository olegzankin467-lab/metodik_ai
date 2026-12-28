import asyncio
from google import genai

from app.config import settings

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


async def generate_reply(prompt: str, system_instruction: str | None = None) -> str:
    """Generate a response from Gemini without blocking the event loop."""
    client = get_client()

    def _call() -> str:
        config = {"system_instruction": system_instruction} if system_instruction else None
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=config,
        )
        return response.text or "Не удалось сформировать ответ."

    return await asyncio.to_thread(_call)
