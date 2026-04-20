from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import ConversationStage, ConversationStatus
from app.models.conversation import Conversation


class ConversationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active_for_user(self, user_id: int) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation)
            .where(
                Conversation.user_id == user_id,
                Conversation.status.in_(
                    [ConversationStatus.ACTIVE, ConversationStatus.VISIT_CONFIRMED]
                ),
            )
            .order_by(Conversation.updated_at.desc())
        )
        return result.scalars().first()

    async def create_for_user(self, user_id: int) -> Conversation:
        conversation = Conversation(
            user_id=user_id,
            current_stage=ConversationStage.NEW,
            status=ConversationStatus.ACTIVE,
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation
