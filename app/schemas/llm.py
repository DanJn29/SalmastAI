from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import ConversationStage, LLMIntent, MessageRole
from app.schemas.conversation import StoreProfileSnapshot


class LLMHistoryItem(BaseModel):
    role: MessageRole
    text: str
    intent: LLMIntent
    stage: ConversationStage


class LLMRequest(BaseModel):
    current_stage: ConversationStage
    user_text: str = Field(min_length=1)
    store_profile: StoreProfileSnapshot
    history: list[LLMHistoryItem] = Field(default_factory=list)


class LLMReply(BaseModel):
    model_config = ConfigDict(use_enum_values=False)

    reply_text: str = Field(min_length=1)
    intent: LLMIntent
    stage: ConversationStage
    should_offer_visit: bool
    should_handoff: bool

    @field_validator("reply_text")
    @classmethod
    def strip_reply_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reply_text cannot be empty")
        return cleaned
