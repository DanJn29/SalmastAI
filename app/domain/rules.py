from __future__ import annotations

import re

from app.domain.enums import ConversationStage, ConversationStatus, LLMIntent
from app.schemas.conversation import StoreProfileSnapshot
from app.schemas.llm import LLMReply

EXACT_PRICE_PATTERN = re.compile(
    r"(?<!\w)(?:֏|\$|€|₽)?\s?\d{2,3}(?:[ ,.]?\d{3})+(?:\s?(?:dram|drams|amd|usd|eur|rub|֏))?(?!\w)",
    re.IGNORECASE,
)
STOCK_PROMISE_PATTERN = re.compile(
    r"\b(in stock|available now|guaranteed|definitely available|ready today|surely available)\b",
    re.IGNORECASE,
)
HUMAN_REQUEST_PATTERN = re.compile(
    r"\b(manager|human|person|consultant|operator|salesperson|staff)\b|"
    r"(խորհրդատու|մենեջեր|մարդ)|(менеджер|человек|оператор)",
    re.IGNORECASE,
)
FRUSTRATION_PATTERN = re.compile(
    r"\b(not helpful|useless|bad service|annoying|frustrated|angry|wrong)\b|"
    r"(չի օգնում|վատ)|(бесполезно|не помогает|плохо)",
    re.IGNORECASE,
)

STAGE_ORDER = {
    ConversationStage.NEW: 0,
    ConversationStage.GREETING: 1,
    ConversationStage.NEED_DISCOVERY: 2,
    ConversationStage.PRODUCT_INTEREST: 3,
    ConversationStage.VISIT_OFFER: 4,
    ConversationStage.VISIT_CONFIRMED: 5,
    ConversationStage.HANDOFF: 6,
}


def resolve_stage(
    current_stage: ConversationStage,
    proposed_stage: ConversationStage,
    intent: LLMIntent,
    user_text: str,
) -> ConversationStage:
    if intent == LLMIntent.VISIT_INTEREST:
        return ConversationStage.VISIT_CONFIRMED

    if current_stage == ConversationStage.NEW:
        minimum_stage = ConversationStage.GREETING
    else:
        minimum_stage = current_stage

    if proposed_stage == ConversationStage.HANDOFF:
        return ConversationStage.HANDOFF

    if STAGE_ORDER[proposed_stage] < STAGE_ORDER[minimum_stage]:
        return minimum_stage

    if current_stage == ConversationStage.NEW and proposed_stage == ConversationStage.VISIT_OFFER:
        return ConversationStage.GREETING

    if intent in {LLMIntent.PRICE_QUESTION, LLMIntent.AVAILABILITY_QUESTION} and current_stage in {
        ConversationStage.GREETING,
        ConversationStage.NEED_DISCOVERY,
        ConversationStage.PRODUCT_INTEREST,
    }:
        return ConversationStage.VISIT_OFFER

    if intent == LLMIntent.PRODUCT_INTEREST and current_stage in {
        ConversationStage.GREETING,
        ConversationStage.NEED_DISCOVERY,
    }:
        return ConversationStage.PRODUCT_INTEREST

    if intent == LLMIntent.NEEDS and current_stage in {
        ConversationStage.NEW,
        ConversationStage.GREETING,
    }:
        return ConversationStage.NEED_DISCOVERY

    if asks_to_visit(user_text):
        return ConversationStage.VISIT_CONFIRMED

    return proposed_stage


def asks_to_visit(user_text: str) -> bool:
    pattern = re.compile(
        r"\b(visit|come in|come today|come tomorrow|address|where are you)\b|"
        r"(գալ|հասցե)|(прийти|адрес|подъехать)",
        re.IGNORECASE,
    )
    return bool(pattern.search(user_text))


def should_offer_visit(
    current_stage: ConversationStage,
    resolved_stage: ConversationStage,
    intent: LLMIntent,
    llm_reply: LLMReply,
) -> bool:
    if resolved_stage in {ConversationStage.VISIT_OFFER, ConversationStage.VISIT_CONFIRMED}:
        return True
    if llm_reply.should_offer_visit and current_stage != ConversationStage.NEW:
        return True
    if intent in {LLMIntent.PRICE_QUESTION, LLMIntent.AVAILABILITY_QUESTION} and current_stage != ConversationStage.NEW:
        return True
    return False


def should_handoff(
    user_text: str,
    intent: LLMIntent,
    llm_reply: LLMReply,
    recent_unknown_assistant_count: int,
) -> bool:
    if intent == LLMIntent.HANDOFF_REQUEST or llm_reply.should_handoff:
        return True
    if HUMAN_REQUEST_PATTERN.search(user_text):
        return True
    if FRUSTRATION_PATTERN.search(user_text):
        return True
    if intent == LLMIntent.UNKNOWN and recent_unknown_assistant_count >= 2:
        return True
    return False


def derive_status(stage: ConversationStage) -> ConversationStatus:
    if stage == ConversationStage.VISIT_CONFIRMED:
        return ConversationStatus.VISIT_CONFIRMED
    if stage == ConversationStage.HANDOFF:
        return ConversationStatus.HANDOFF
    return ConversationStatus.ACTIVE


def sanitize_reply_text(
    reply_text: str,
    stage: ConversationStage,
    store_profile: StoreProfileSnapshot,
) -> str:
    sanitized = " ".join(reply_text.strip().split())
    if EXACT_PRICE_PATTERN.search(sanitized):
        sanitized = (
            "We can help with the current price range in the store, because it may vary by size, "
            "material, and collection."
        )
    elif STOCK_PROMISE_PATTERN.search(sanitized):
        sanitized = (
            "Availability can change, so the safest option is to visit the store and our team will "
            "show you the current options."
        )

    if stage in {ConversationStage.VISIT_OFFER, ConversationStage.VISIT_CONFIRMED}:
        visit_cta = store_profile.visit_cta.strip()
        if visit_cta and visit_cta.lower() not in sanitized.lower():
            sanitized = f"{sanitized} {visit_cta}".strip()

    return sanitized


def handoff_reply_text() -> str:
    return (
        "I’ll ask a store manager to continue this with you. They will follow up soon, and you’re "
        "also welcome to visit the store for direct help."
    )
