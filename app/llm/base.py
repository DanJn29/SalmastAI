from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.llm import LLMReply, LLMRequest


class BaseLLMProvider(ABC):
    @abstractmethod
    async def generate_reply(self, request: LLMRequest) -> LLMReply:
        raise NotImplementedError
