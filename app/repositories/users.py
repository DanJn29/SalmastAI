from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.conversation import ConversationInput


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_telegram_user_id(self, telegram_user_id: int) -> User | None:
        result = await self.session.execute(
            select(User).where(User.telegram_user_id == telegram_user_id)
        )
        return result.scalar_one_or_none()

    async def upsert_from_input(self, payload: ConversationInput) -> User:
        user = await self.get_by_telegram_user_id(payload.telegram_user_id)
        if user is None:
            user = User(
                telegram_user_id=payload.telegram_user_id,
                telegram_chat_id=payload.chat_id,
                first_name=payload.first_name,
                username=payload.username,
            )
            self.session.add(user)
            await self.session.flush()
            return user

        user.telegram_chat_id = payload.chat_id
        user.first_name = payload.first_name
        user.username = payload.username
        await self.session.flush()
        return user
