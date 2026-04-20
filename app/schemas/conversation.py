from __future__ import annotations

from pydantic import BaseModel, Field

from app.domain.enums import ConversationStage, ConversationStatus, LLMIntent, MessageRole


class ConversationInput(BaseModel):
    update_id: int
    chat_id: int
    telegram_user_id: int
    first_name: str = Field(min_length=1)
    username: str | None = None
    text: str = Field(min_length=1)


class ConversationHistoryItem(BaseModel):
    role: MessageRole
    text: str
    intent: LLMIntent
    stage: ConversationStage


class StoreProfileSnapshot(BaseModel):
    store_name: str
    address: str
    working_hours: str
    phone: str | None = None
    about: str
    product_categories: str
    visit_cta: str


class ConversationResult(BaseModel):
    conversation_id: int
    reply_text: str
    stage: ConversationStage
    status: ConversationStatus
    intent: LLMIntent
    handoff: bool
