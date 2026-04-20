from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Salmast AI Backend"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = False

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/salmast_ai"
    redis_url: str = "redis://localhost:6379/0"

    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout_seconds: float = 30.0

    telegram_bot_token: str = Field(default="")
    telegram_webhook_secret: str | None = None
    telegram_manager_chat_id: int | None = None

    store_name: str = "Salmast"
    store_address: str = "Yerevan, Armenia"
    store_working_hours: str = "Every day, 10:00-20:00"
    store_phone: str | None = None
    store_about: str = "Furniture store in Armenia."
    store_product_categories: str = "sofas, beds, tables, wardrobes, chairs"
    store_visit_cta: str = "You can visit our store to see the best matching options in person."

    telegram_send_timeout_seconds: float = 15.0


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
