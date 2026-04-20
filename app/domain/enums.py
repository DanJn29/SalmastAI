from __future__ import annotations

from enum import Enum


class ConversationStage(str, Enum):
    NEW = "new"
    GREETING = "greeting"
    NEED_DISCOVERY = "need_discovery"
    PRODUCT_INTEREST = "product_interest"
    VISIT_OFFER = "visit_offer"
    VISIT_CONFIRMED = "visit_confirmed"
    HANDOFF = "handoff"


class ConversationStatus(str, Enum):
    ACTIVE = "active"
    VISIT_CONFIRMED = "visit_confirmed"
    HANDOFF = "handoff"


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


class LLMIntent(str, Enum):
    GREETING = "greeting"
    NEEDS = "needs"
    PRODUCT_INTEREST = "product_interest"
    PRICE_QUESTION = "price_question"
    AVAILABILITY_QUESTION = "availability_question"
    VISIT_INTEREST = "visit_interest"
    HANDOFF_REQUEST = "handoff_request"
    OTHER = "other"
    UNKNOWN = "unknown"
