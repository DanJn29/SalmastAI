from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.domain.enums import ConversationStage, ConversationStatus, LLMIntent
from app.models.conversation import Conversation
from app.models.handoff_event import HandoffEvent
from app.models.message import Message
from app.models.store_profile import StoreProfile
from app.models.user import User
from app.schemas.conversation import ConversationInput
from app.schemas.llm import LLMReply
from app.services.conversation import ConversationService


class FakeStateCache:
    def __init__(self) -> None:
        self.stages: dict[int, ConversationStage] = {}

    async def get_conversation_stage(self, conversation_id: int) -> ConversationStage | None:
        return self.stages.get(conversation_id)

    async def set_conversation_stage(self, conversation_id: int, stage: ConversationStage) -> None:
        self.stages[conversation_id] = stage


class FakeTelegramClient:
    def __init__(self) -> None:
        self.sent_messages: list[tuple[int, str]] = []

    async def send_message(self, chat_id: int, text: str) -> dict:
        self.sent_messages.append((chat_id, text))
        return {"ok": True}


class QueueLLMProvider:
    def __init__(self, replies: list[LLMReply]) -> None:
        self.replies = replies

    async def generate_reply(self, request) -> LLMReply:
        return self.replies.pop(0)


async def seed_store_profile(session: AsyncSession) -> None:
    session.add(
        StoreProfile(
            store_name="Salmast",
            address="Yerevan",
            working_hours="10:00-20:00",
            phone="+37400000000",
            about="Furniture store",
            product_categories="sofas, beds",
            visit_cta="Please visit our store to compare suitable options in person.",
            is_active=True,
        )
    )
    await session.commit()


def build_settings() -> Settings:
    return Settings(
        telegram_bot_token="token",
        telegram_manager_chat_id=-1001234567890,
    )


@pytest.mark.asyncio
async def test_new_user_creates_records_and_replies(db_session: AsyncSession) -> None:
    await seed_store_profile(db_session)
    service = ConversationService(
        session=db_session,
        llm_provider=QueueLLMProvider(
            [
                LLMReply(
                    reply_text="Welcome to Salmast. What kind of furniture are you looking for?",
                    intent=LLMIntent.GREETING,
                    stage=ConversationStage.GREETING,
                    should_offer_visit=False,
                    should_handoff=False,
                )
            ]
        ),
        state_cache=FakeStateCache(),
        telegram_client=FakeTelegramClient(),
        settings=build_settings(),
    )

    result = await service.handle_message(
        ConversationInput(
            update_id=1,
            chat_id=1001,
            telegram_user_id=2001,
            first_name="Anna",
            username="anna",
            text="Hello",
        )
    )

    users = (await db_session.execute(select(User))).scalars().all()
    conversations = (await db_session.execute(select(Conversation))).scalars().all()
    messages = (await db_session.execute(select(Message))).scalars().all()

    assert len(users) == 1
    assert len(conversations) == 1
    assert len(messages) == 2
    assert result.stage == ConversationStage.GREETING
    assert result.status == ConversationStatus.ACTIVE


@pytest.mark.asyncio
async def test_price_question_is_sanitized_and_moves_to_visit_offer(
    db_session: AsyncSession,
) -> None:
    await seed_store_profile(db_session)
    telegram_client = FakeTelegramClient()
    service = ConversationService(
        session=db_session,
        llm_provider=QueueLLMProvider(
            [
                LLMReply(
                    reply_text="What kind of sofa are you looking for?",
                    intent=LLMIntent.NEEDS,
                    stage=ConversationStage.NEED_DISCOVERY,
                    should_offer_visit=False,
                    should_handoff=False,
                ),
                LLMReply(
                    reply_text="This sofa is 120 000 դրամ and definitely available now.",
                    intent=LLMIntent.PRICE_QUESTION,
                    stage=ConversationStage.PRODUCT_INTEREST,
                    should_offer_visit=False,
                    should_handoff=False,
                ),
            ]
        ),
        state_cache=FakeStateCache(),
        telegram_client=telegram_client,
        settings=build_settings(),
    )

    await service.handle_message(
        ConversationInput(
            update_id=1,
            chat_id=1001,
            telegram_user_id=2001,
            first_name="Anna",
            username="anna",
            text="I need a sofa for a small living room",
        )
    )
    result = await service.handle_message(
        ConversationInput(
            update_id=2,
            chat_id=1001,
            telegram_user_id=2001,
            first_name="Anna",
            username="anna",
            text="How much is it?",
        )
    )

    assert result.stage == ConversationStage.VISIT_OFFER
    assert "120" not in result.reply_text
    assert "available now" not in result.reply_text.lower()
    assert "visit our store" in result.reply_text.lower()
    assert telegram_client.sent_messages[-1][0] == 1001


@pytest.mark.asyncio
async def test_handoff_creates_event_and_notifies_manager(db_session: AsyncSession) -> None:
    await seed_store_profile(db_session)
    telegram_client = FakeTelegramClient()
    service = ConversationService(
        session=db_session,
        llm_provider=QueueLLMProvider(
            [
                LLMReply(
                    reply_text="I can help with that.",
                    intent=LLMIntent.OTHER,
                    stage=ConversationStage.GREETING,
                    should_offer_visit=False,
                    should_handoff=False,
                )
            ]
        ),
        state_cache=FakeStateCache(),
        telegram_client=telegram_client,
        settings=build_settings(),
    )

    result = await service.handle_message(
        ConversationInput(
            update_id=3,
            chat_id=1002,
            telegram_user_id=2002,
            first_name="Mariam",
            username=None,
            text="I want to speak to a manager",
        )
    )

    handoff_events = (await db_session.execute(select(HandoffEvent))).scalars().all()
    assert result.stage == ConversationStage.HANDOFF
    assert result.status == ConversationStatus.HANDOFF
    assert len(handoff_events) == 1
    assert handoff_events[0].staff_notified is True
    assert telegram_client.sent_messages[0][0] == 1002
    assert telegram_client.sent_messages[1][0] == build_settings().telegram_manager_chat_id
