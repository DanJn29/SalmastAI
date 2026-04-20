from __future__ import annotations

import asyncio

from app.core.config import get_settings
from app.core.db import AsyncSessionLocal, engine
from app.repositories.store_profiles import StoreProfilesRepository


async def seed_store_profile() -> None:
    settings = get_settings()
    async with AsyncSessionLocal() as session:
        repository = StoreProfilesRepository(session)
        profile = await repository.upsert_active(
            store_name=settings.store_name,
            address=settings.store_address,
            working_hours=settings.store_working_hours,
            phone=settings.store_phone,
            about=settings.store_about,
            product_categories=settings.store_product_categories,
            visit_cta=settings.store_visit_cta,
        )
        await session.commit()
        print(f"Seeded active store profile #{profile.id} for {profile.store_name}")
    await engine.dispose()


def main() -> None:
    asyncio.run(seed_store_profile())


if __name__ == "__main__":
    main()

