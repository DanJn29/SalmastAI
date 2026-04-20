from __future__ import annotations

from sqlalchemy import Enum, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.enums import ConversationStage, LLMIntent, MessageRole
from app.models.base import Base, CreatedAtMixin


class Message(CreatedAtMixin, Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[MessageRole] = mapped_column(Enum(MessageRole, native_enum=False), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[LLMIntent] = mapped_column(
        Enum(LLMIntent, native_enum=False),
        default=LLMIntent.UNKNOWN,
        nullable=False,
    )
    stage: Mapped[ConversationStage] = mapped_column(
        Enum(ConversationStage, native_enum=False),
        default=ConversationStage.NEW,
        nullable=False,
    )

    conversation = relationship("Conversation", back_populates="messages")
