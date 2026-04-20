from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.store_profile import StoreProfile


class StoreProfilesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active(self) -> StoreProfile | None:
        result = await self.session.execute(
            select(StoreProfile)
            .where(StoreProfile.is_active.is_(True))
            .order_by(StoreProfile.updated_at.desc(), StoreProfile.id.desc())
        )
        return result.scalars().first()

    async def upsert_active(
        self,
        *,
        store_name: str,
        address: str,
        working_hours: str,
        phone: str | None,
        about: str,
        product_categories: str,
        visit_cta: str,
    ) -> StoreProfile:
        profile = await self.get_active()
        if profile is None:
            profile = StoreProfile(
                store_name=store_name,
                address=address,
                working_hours=working_hours,
                phone=phone,
                about=about,
                product_categories=product_categories,
                visit_cta=visit_cta,
                is_active=True,
            )
            self.session.add(profile)
            await self.session.flush()
            return profile

        profile.store_name = store_name
        profile.address = address
        profile.working_hours = working_hours
        profile.phone = phone
        profile.about = about
        profile.product_categories = product_categories
        profile.visit_cta = visit_cta
        profile.is_active = True
        await self.session.flush()
        return profile
