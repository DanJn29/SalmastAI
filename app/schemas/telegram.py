from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.conversation import ConversationInput


class TelegramUserSchema(BaseModel):
    id: int
    first_name: str | None = None
    username: str | None = None


class TelegramChatSchema(BaseModel):
    id: int
    type: str | None = None


class TelegramMessageSchema(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message_id: int
    from_user: TelegramUserSchema = Field(alias="from")
    chat: TelegramChatSchema
    text: str | None = None


class TelegramUpdateSchema(BaseModel):
    update_id: int
    message: TelegramMessageSchema | None = None


def normalize_telegram_update(update: TelegramUpdateSchema) -> ConversationInput | None:
    if update.message is None:
        return None

    text = (update.message.text or "").strip()
    if not text:
        return None

    first_name = (update.message.from_user.first_name or "").strip() or "Customer"
    return ConversationInput(
        update_id=update.update_id,
        chat_id=update.message.chat.id,
        telegram_user_id=update.message.from_user.id,
        first_name=first_name,
        username=update.message.from_user.username,
        text=text,
    )
