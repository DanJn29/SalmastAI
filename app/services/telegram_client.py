from __future__ import annotations

import httpx

from app.core.config import Settings


class TelegramClient:
    def __init__(self, settings: Settings) -> None:
        self.base_url = f"https://api.telegram.org/bot{settings.telegram_bot_token}"
        self.timeout = httpx.Timeout(settings.telegram_send_timeout_seconds)

    async def send_message(self, chat_id: int, text: str) -> dict:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout) as client:
            response = await client.post(
                "/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": text,
                },
            )
            response.raise_for_status()
            payload = response.json()

        if not payload.get("ok", False):
            raise httpx.HTTPStatusError(
                "Telegram Bot API returned an error payload",
                request=response.request,
                response=response,
            )
        return payload
