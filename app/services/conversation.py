from __future__ import annotations

import logging

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.domain.enums import ConversationStage, LLMIntent, MessageRole
from app.domain.rules import (
    derive_status,
    handoff_reply_text,
    resolve_stage,
    sanitize_reply_text,
    should_handoff,
    should_offer_visit,
)
from app.llm.base import BaseLLMProvider
from app.models.store_profile import StoreProfile
from app.models.handoff_event import HandoffEvent
from app.repositories.conversations import ConversationsRepository
from app.repositories.handoff_events import HandoffEventsRepository
from app.repositories.messages import MessagesRepository
from app.repositories.store_profiles import StoreProfilesRepository
from app.repositories.users import UsersRepository
from app.schemas.conversation import (
    ConversationHistoryItem,
    ConversationInput,
    ConversationResult,
    StoreProfileSnapshot,
)
from app.schemas.llm import LLMHistoryItem, LLMRequest
from app.services.state_cache import StateCache
from app.services.telegram_client import TelegramClient

logger = logging.getLogger(__name__)


class ConversationService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        llm_provider: BaseLLMProvider,
        state_cache: StateCache,
        telegram_client: TelegramClient,
        settings: Settings,
    ) -> None:
        self.session = session
        self.llm_provider = llm_provider
        self.state_cache = state_cache
        self.telegram_client = telegram_client
        self.settings = settings
        self.users = UsersRepository(session)
        self.conversations = ConversationsRepository(session)
        self.messages = MessagesRepository(session)
        self.store_profiles = StoreProfilesRepository(session)
        self.handoff_events = HandoffEventsRepository(session)

    async def handle_message(self, payload: ConversationInput) -> ConversationResult:
        handoff_event: HandoffEvent | None = None
        try:
            user = await self.users.upsert_from_input(payload)
            conversation = await self.conversations.get_active_for_user(user.id)
            if conversation is None:
                conversation = await self.conversations.create_for_user(user.id)

            current_stage = conversation.current_stage
            cached_stage = await self.state_cache.get_conversation_stage(conversation.id)
            if cached_stage is not None and cached_stage.value != current_stage.value:
                current_stage = cached_stage
                conversation.current_stage = cached_stage

            user_message = await self.messages.create(
                conversation_id=conversation.id,
                role=MessageRole.USER,
                text=payload.text,
                intent=LLMIntent.UNKNOWN,
                stage=current_stage,
            )

            recent_history = await self.messages.list_recent(conversation.id, limit=8)
            store_profile = await self.store_profiles.get_active()
            snapshot = self._store_profile_snapshot(store_profile)

            llm_reply = await self.llm_provider.generate_reply(
                LLMRequest(
                    current_stage=current_stage,
                    user_text=payload.text,
                    history=[
                        LLMHistoryItem(
                            role=item.role,
                            text=item.text,
                            intent=item.intent,
                            stage=item.stage,
                        )
                        for item in recent_history
                    ],
                    store_profile=snapshot,
                )
            )

            user_message.intent = llm_reply.intent
            recent_unknown_count = await self.messages.count_recent_unknown_assistant_messages(
                conversation.id
            )

            final_stage = resolve_stage(
                current_stage=current_stage,
                proposed_stage=llm_reply.stage,
                intent=llm_reply.intent,
                user_text=payload.text,
            )

            if should_offer_visit(
                current_stage=current_stage,
                resolved_stage=final_stage,
                intent=llm_reply.intent,
                llm_reply=llm_reply,
            ) and final_stage not in {
                ConversationStage.VISIT_CONFIRMED,
                ConversationStage.HANDOFF,
            }:
                final_stage = ConversationStage.VISIT_OFFER

            handoff = should_handoff(
                user_text=payload.text,
                intent=llm_reply.intent,
                llm_reply=llm_reply,
                recent_unknown_assistant_count=recent_unknown_count,
            )
            if handoff:
                final_stage = ConversationStage.HANDOFF

            reply_text = handoff_reply_text() if handoff else llm_reply.reply_text
            reply_text = sanitize_reply_text(reply_text, final_stage, snapshot)

            status = derive_status(final_stage)
            conversation.current_stage = final_stage
            conversation.status = status

            await self.messages.create(
                conversation_id=conversation.id,
                role=MessageRole.ASSISTANT,
                text=reply_text,
                intent=llm_reply.intent,
                stage=final_stage,
            )

            if handoff:
                handoff_event = await self.handoff_events.create(
                    conversation_id=conversation.id,
                    reason=self._handoff_reason(payload.text, llm_reply.intent),
                    staff_chat_id=self.settings.telegram_manager_chat_id,
                )

            await self.telegram_client.send_message(payload.chat_id, reply_text)
            await self.session.commit()
            await self.state_cache.set_conversation_stage(conversation.id, final_stage)

            if handoff and handoff_event and self.settings.telegram_manager_chat_id:
                await self._notify_manager_chat(
                    handoff_event=handoff_event,
                    manager_chat_id=self.settings.telegram_manager_chat_id,
                    payload=payload,
                    history=[
                        ConversationHistoryItem(
                            role=item.role,
                            text=item.text,
                            intent=item.intent,
                            stage=item.stage,
                        )
                        for item in recent_history[-4:]
                    ],
                    latest_reply=reply_text,
                )

            return ConversationResult(
                conversation_id=conversation.id,
                reply_text=reply_text,
                stage=final_stage,
                status=status,
                intent=llm_reply.intent,
                handoff=handoff,
            )
        except Exception:
            await self.session.rollback()
            raise

    def _store_profile_snapshot(self, store_profile: StoreProfile | None) -> StoreProfileSnapshot:
        if store_profile is not None:
            return StoreProfileSnapshot(
                store_name=store_profile.store_name,
                address=store_profile.address,
                working_hours=store_profile.working_hours,
                phone=store_profile.phone,
                about=store_profile.about,
                product_categories=store_profile.product_categories,
                visit_cta=store_profile.visit_cta,
            )

        return StoreProfileSnapshot(
            store_name=self.settings.store_name,
            address=self.settings.store_address,
            working_hours=self.settings.store_working_hours,
            phone=self.settings.store_phone,
            about=self.settings.store_about,
            product_categories=self.settings.store_product_categories,
            visit_cta=self.settings.store_visit_cta,
        )

    def _handoff_reason(self, user_text: str, intent: LLMIntent) -> str:
        if intent == LLMIntent.HANDOFF_REQUEST:
            return "user_requested_human"
        lowered = user_text.lower()
        if any(token in lowered for token in ["manager", "human", "consultant", "operator"]):
            return "explicit_human_request"
        return "low_confidence_or_frustration"

    async def _notify_manager_chat(
        self,
        *,
        handoff_event: HandoffEvent,
        manager_chat_id: int,
        payload: ConversationInput,
        history: list[ConversationHistoryItem],
        latest_reply: str,
    ) -> None:
        history_lines = [
            f"{item.role.value}: {item.text} (intent={item.intent.value}, stage={item.stage.value})"
            for item in history
        ]
        history_text = "\n".join(history_lines) if history_lines else "No previous history"
        manager_text = (
            "New Salmast handoff request\n"
            f"Customer: {payload.first_name}"
            f"{f' (@{payload.username})' if payload.username else ''}\n"
            f"Chat ID: {payload.chat_id}\n"
            f"User ID: {payload.telegram_user_id}\n"
            f"Latest user message: {payload.text}\n"
            f"Assistant reply: {latest_reply}\n"
            f"Recent history:\n{history_text}"
        )

        try:
            await self.telegram_client.send_message(manager_chat_id, manager_text)
            await self.handoff_events.mark_notified(handoff_event)
            await self.session.commit()
        except httpx.HTTPError:
            logger.exception("Failed to notify manager chat for handoff event %s", handoff_event.id)
