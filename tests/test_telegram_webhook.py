from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.routes.telegram import (
    get_app_settings,
    get_conversation_service,
    get_state_cache,
    router,
)
from app.core.config import Settings
from app.domain.enums import ConversationStage, ConversationStatus, LLMIntent
from app.schemas.conversation import ConversationResult


class FakeStateCache:
    def __init__(self) -> None:
        self.claimed: set[int] = set()

    async def claim_update(self, update_id: int) -> bool:
        if update_id in self.claimed:
            return False
        self.claimed.add(update_id)
        return True

    async def release_update(self, update_id: int) -> None:
        self.claimed.discard(update_id)


class FakeConversationService:
    def __init__(self) -> None:
        self.payloads = []

    async def handle_message(self, payload):
        self.payloads.append(payload)
        return ConversationResult(
            conversation_id=1,
            reply_text="reply",
            stage=ConversationStage.GREETING,
            status=ConversationStatus.ACTIVE,
            intent=LLMIntent.GREETING,
            handoff=False,
        )


@pytest.fixture
def test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)

    fake_state_cache = FakeStateCache()
    fake_conversation_service = FakeConversationService()
    settings = Settings(
        telegram_bot_token="token",
        telegram_webhook_secret="secret",
    )

    async def override_state_cache():
        return fake_state_cache

    async def override_conversation_service():
        return fake_conversation_service

    def override_settings():
        return settings

    app.dependency_overrides[get_state_cache] = override_state_cache
    app.dependency_overrides[get_conversation_service] = override_conversation_service
    app.dependency_overrides[get_app_settings] = override_settings
    return app


@pytest.mark.asyncio
async def test_webhook_accepts_valid_message_update(test_app: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
            json={
                "update_id": 1,
                "message": {
                    "message_id": 10,
                    "from": {"id": 100, "first_name": "Anna", "username": "anna"},
                    "chat": {"id": 200, "type": "private"},
                    "text": "Hello",
                },
            },
        )

    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert response.json()["stage"] == "greeting"


@pytest.mark.asyncio
async def test_webhook_ignores_unsupported_update(test_app: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
            json={"update_id": 2},
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "ignored": True}


@pytest.mark.asyncio
async def test_webhook_rejects_bad_secret(test_app: FastAPI) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            json={"update_id": 3},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_webhook_skips_duplicate_update(test_app: FastAPI) -> None:
    payload = {
        "update_id": 4,
        "message": {
            "message_id": 11,
            "from": {"id": 100, "first_name": "Anna", "username": "anna"},
            "chat": {"id": 200, "type": "private"},
            "text": "Hello again",
        },
    }
    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        first_response = await client.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
            json=payload,
        )
        second_response = await client.post(
            "/api/v1/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
            json=payload,
        )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json() == {"ok": True, "duplicate": True}
