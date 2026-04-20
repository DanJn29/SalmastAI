from __future__ import annotations

import pytest

from app.core.config import Settings
from app.domain.enums import ConversationStage, LLMIntent, MessageRole
from app.llm.ollama import OllamaProvider
from app.schemas.conversation import StoreProfileSnapshot
from app.schemas.llm import LLMHistoryItem, LLMRequest


def build_provider() -> OllamaProvider:
    return OllamaProvider(Settings(telegram_bot_token="token"))


def build_request() -> LLMRequest:
    return LLMRequest(
        current_stage=ConversationStage.GREETING,
        user_text="I need a sofa",
        store_profile=StoreProfileSnapshot(
            store_name="Salmast",
            address="Yerevan",
            working_hours="10:00-20:00",
            phone="+37400000000",
            about="Furniture store",
            product_categories="sofas, beds",
            visit_cta="Visit the store to compare options in person.",
        ),
        history=[
            LLMHistoryItem(
                role=MessageRole.USER,
                text="Hello",
                intent=LLMIntent.GREETING,
                stage=ConversationStage.GREETING,
            )
        ],
    )


def test_parse_strict_json_reply() -> None:
    provider = build_provider()
    reply = provider.parse_llm_reply(
        """
        {
          "reply_text": "We have several sofa options. Visiting the store is the best way to compare them.",
          "intent": "product_interest",
          "stage": "product_interest",
          "should_offer_visit": true,
          "should_handoff": false
        }
        """
    )

    assert reply.intent == LLMIntent.PRODUCT_INTEREST
    assert reply.stage == ConversationStage.PRODUCT_INTEREST


def test_parse_embedded_json_reply() -> None:
    provider = build_provider()
    reply = provider.parse_llm_reply(
        """
        Here is your JSON:
        {
          "reply_text": "Please visit the store and we can show current options.",
          "intent": "availability_question",
          "stage": "visit_offer",
          "should_offer_visit": true,
          "should_handoff": false
        }
        """
    )

    assert reply.intent == LLMIntent.AVAILABILITY_QUESTION
    assert reply.stage == ConversationStage.VISIT_OFFER


@pytest.mark.asyncio
async def test_invalid_ollama_output_falls_back() -> None:
    provider = build_provider()

    async def invalid_generate(prompt: str) -> str:
        return "not json"

    provider._generate = invalid_generate  # type: ignore[method-assign]
    reply = await provider.generate_reply(build_request())

    assert reply.intent == LLMIntent.UNKNOWN
    assert reply.reply_text
