from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import LLMIntent, MessageRole
from app.models.message import Message


class MessagesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        conversation_id: int,
        role: MessageRole,
        text: str,
        intent: LLMIntent,
        stage,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            text=text,
            intent=intent,
            stage=stage,
        )
        self.session.add(message)
        await self.session.flush()
        return message

    async def list_recent(self, conversation_id: int, limit: int = 8) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def count_recent_unknown_assistant_messages(
        self,
        conversation_id: int,
        limit: int = 3,
    ) -> int:
        subquery = (
            select(Message.id)
            .where(
                Message.conversation_id == conversation_id,
                Message.role == MessageRole.ASSISTANT,
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
            .subquery()
        )
        result = await self.session.execute(
            select(func.count())
            .select_from(Message)
            .where(
                Message.id.in_(select(subquery.c.id)),
                Message.intent == LLMIntent.UNKNOWN,
            )
        )
        return int(result.scalar_one())
