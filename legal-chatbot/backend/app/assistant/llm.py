from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from app.config import settings


class Gemini:
    """The only file that talks to the language model."""

    def __init__(self) -> None:
        self.client = None
        if settings.gemini_api_key:
            self.client = AsyncOpenAI(
                api_key=settings.gemini_api_key, base_url=settings.gemini_base_url, timeout=60
            )

    @property
    def available(self) -> bool:
        return self.client is not None

    async def complete(self, messages: list[dict]) -> str:
        reply = await self.client.chat.completions.create(
            model=settings.gemini_model, messages=messages
        )
        return (reply.choices[0].message.content or "").strip()

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        reply = await self.client.chat.completions.create(
            model=settings.gemini_model, messages=messages, stream=True
        )
        async for part in reply:
            if part.choices and part.choices[0].delta.content:
                yield part.choices[0].delta.content
