from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.handoff_event import HandoffEvent


class HandoffEventsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        conversation_id: int,
        reason: str,
        staff_chat_id: int | None,
    ) -> HandoffEvent:
        handoff_event = HandoffEvent(
            conversation_id=conversation_id,
            reason=reason,
            staff_chat_id=staff_chat_id,
            staff_notified=False,
        )
        self.session.add(handoff_event)
        await self.session.flush()
        return handoff_event

    async def mark_notified(self, handoff_event: HandoffEvent) -> HandoffEvent:
        handoff_event.staff_notified = True
        await self.session.flush()
        return handoff_event
