from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.db import get_db_session
from app.core.redis import get_redis_client
from app.llm.factory import create_llm_provider
from app.schemas.telegram import TelegramUpdateSchema, normalize_telegram_update
from app.services.conversation import ConversationService
from app.services.state_cache import StateCache
from app.services.telegram_client import TelegramClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/telegram", tags=["telegram"])


def get_app_settings() -> Settings:
    return get_settings()


async def get_state_cache() -> StateCache:
    return StateCache(await get_redis_client())


def get_telegram_client(
    settings: Settings = Depends(get_app_settings),
) -> TelegramClient:
    return TelegramClient(settings)


async def get_conversation_service(
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
    state_cache: StateCache = Depends(get_state_cache),
    telegram_client: TelegramClient = Depends(get_telegram_client),
) -> ConversationService:
    return ConversationService(
        session=session,
        llm_provider=create_llm_provider(settings),
        state_cache=state_cache,
        telegram_client=telegram_client,
        settings=settings,
    )


@router.post("/webhook", summary="Telegram webhook")
async def telegram_webhook(
    update: TelegramUpdateSchema,
    request: Request,
    settings: Settings = Depends(get_app_settings),
    state_cache: StateCache = Depends(get_state_cache),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> dict[str, object]:
    if settings.telegram_webhook_secret:
        secret_token = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
        if secret_token != settings.telegram_webhook_secret:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid Telegram webhook secret",
            )

    payload = normalize_telegram_update(update)
    if payload is None:
        return {"ok": True, "ignored": True}

    claimed = await state_cache.claim_update(payload.update_id)
    if not claimed:
        return {"ok": True, "duplicate": True}

    try:
        result = await conversation_service.handle_message(payload)
    except Exception as exc:  # pragma: no cover - error path covered by release logic
        await state_cache.release_update(payload.update_id)
        logger.exception("Failed to process Telegram update %s", payload.update_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process update",
        ) from exc

    return {
        "ok": True,
        "conversation_id": result.conversation_id,
        "stage": result.stage.value,
        "handoff": result.handoff,
    }
