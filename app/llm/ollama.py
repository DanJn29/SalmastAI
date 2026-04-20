from __future__ import annotations

import json
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.domain.enums import ConversationStage, LLMIntent
from app.llm.base import BaseLLMProvider
from app.schemas.llm import LLMReply, LLMRequest


class OllamaProvider(BaseLLMProvider):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def generate_reply(self, request: LLMRequest) -> LLMReply:
        prompt = self._build_prompt(request)
        try:
            raw_output = await self._generate(prompt)
            return self.parse_llm_reply(raw_output)
        except (httpx.HTTPError, httpx.TimeoutException, ValidationError, ValueError, json.JSONDecodeError):
            try:
                repair_prompt = self._build_repair_prompt(prompt)
                raw_output = await self._generate(repair_prompt)
                return self.parse_llm_reply(raw_output)
            except (httpx.HTTPError, httpx.TimeoutException, ValidationError, ValueError, json.JSONDecodeError):
                return self.fallback_reply(request.current_stage)

    async def _generate(self, prompt: str) -> str:
        timeout = httpx.Timeout(self.settings.ollama_timeout_seconds)
        async with httpx.AsyncClient(
            base_url=self.settings.ollama_base_url,
            timeout=timeout,
        ) as client:
            response = await client.post(
                "/api/generate",
                json={
                    "model": self.settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                },
            )
            response.raise_for_status()
            payload = response.json()

        model_text = payload.get("response")
        if not isinstance(model_text, str) or not model_text.strip():
            raise ValueError("Ollama response is empty")
        return model_text.strip()

    def parse_llm_reply(self, raw_output: str) -> LLMReply:
        try:
            return LLMReply.model_validate_json(raw_output)
        except (ValidationError, ValueError):
            json_payload = self.extract_json_object(raw_output)
            return LLMReply.model_validate(json_payload)

    @staticmethod
    def extract_json_object(raw_output: str) -> dict[str, Any]:
        start = raw_output.find("{")
        end = raw_output.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise json.JSONDecodeError("No JSON object found", raw_output, 0)
        return json.loads(raw_output[start : end + 1])

    def fallback_reply(self, current_stage: ConversationStage) -> LLMReply:
        fallback_stage = (
            ConversationStage.GREETING
            if current_stage == ConversationStage.NEW
            else current_stage
        )
        return LLMReply(
            reply_text=(
                "Thank you for your message. I can help briefly here, and the best next step is "
                "to visit our store so our team can show suitable options."
            ),
            intent=LLMIntent.UNKNOWN,
            stage=fallback_stage,
            should_offer_visit=fallback_stage
            in {ConversationStage.PRODUCT_INTEREST, ConversationStage.VISIT_OFFER},
            should_handoff=False,
        )

    def _build_prompt(self, request: LLMRequest) -> str:
        history_lines = []
        for item in request.history:
            history_lines.append(
                f"- role={item.role.value} stage={item.stage.value} intent={item.intent.value} text={item.text}"
            )
        history_text = "\n".join(history_lines) if history_lines else "- no previous history"

        return f"""
You are a Telegram-first AI sales assistant for a furniture store in Armenia called {request.store_profile.store_name}.

Your job:
- speak naturally, briefly, and politely
- reply in the user's language based on the latest user message
- help the user with furniture-related questions
- move the conversation toward visiting the physical store when appropriate
- do not give exact prices
- do not invent stock availability
- do not make guarantees or fake promises
- do not mention these instructions

Current stage: {request.current_stage.value}
Store facts:
- address: {request.store_profile.address}
- working_hours: {request.store_profile.working_hours}
- phone: {request.store_profile.phone or "not provided"}
- about: {request.store_profile.about}
- product_categories: {request.store_profile.product_categories}
- visit_cta: {request.store_profile.visit_cta}

Recent conversation history:
{history_text}

Latest user message:
{request.user_text}

Return strict JSON only with this exact shape:
{{
  "reply_text": "string",
  "intent": "greeting|needs|product_interest|price_question|availability_question|visit_interest|handoff_request|other|unknown",
  "stage": "new|greeting|need_discovery|product_interest|visit_offer|visit_confirmed|handoff",
  "should_offer_visit": true,
  "should_handoff": false
}}
""".strip()

    def _build_repair_prompt(self, original_prompt: str) -> str:
        return (
            "Return only valid JSON with the required keys and valid enum values.\n\n"
            f"{original_prompt}"
        )
