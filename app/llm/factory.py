from __future__ import annotations

from app.core.config import Settings
from app.llm.base import BaseLLMProvider
from app.llm.ollama import OllamaProvider


def create_llm_provider(settings: Settings) -> BaseLLMProvider:
    provider_name = settings.llm_provider.lower().strip()
    if provider_name == "ollama":
        return OllamaProvider(settings)
    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")
