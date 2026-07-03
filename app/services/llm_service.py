"""
LLM service — a single abstraction over OpenAI and Gemini.

Every agent calls `llm_service.complete(...)` or `llm_service.complete_json(...)`
rather than importing an SDK directly. This keeps agents provider-agnostic and
makes the LLM swappable via the LLM_PROVIDER env var.
"""

import json
from typing import Any

from openai import AsyncOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.logging import logger
from app.utils.exceptions import LLMError


class LLMService:
    def __init__(self) -> None:
        self.provider = settings.LLM_PROVIDER
        if self.provider == "openai":
            if not settings.OPENAI_API_KEY:
                raise LLMError("OPENAI_API_KEY is not set but LLM_PROVIDER=openai")
            self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            self._model = settings.OPENAI_MODEL
        elif self.provider == "gemini":
            import google.generativeai as genai  # lazy import, optional dependency

            if not settings.GEMINI_API_KEY:
                raise LLMError("GEMINI_API_KEY is not set but LLM_PROVIDER=gemini")
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._client = genai.GenerativeModel(settings.GEMINI_MODEL)
            self._model = settings.GEMINI_MODEL
        else:
            raise LLMError(f"Unsupported LLM_PROVIDER: {self.provider}")

    @retry(wait=wait_exponential(multiplier=1, min=2, max=20), stop=stop_after_attempt(3))
    async def complete(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        """Return raw text completion from the configured provider."""
        try:
            if self.provider == "openai":
                response = await self._client.chat.completions.create(
                    model=self._model,
                    temperature=temperature,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                return response.choices[0].message.content or ""

            # gemini
            prompt = f"{system_prompt}\n\n{user_prompt}"
            result = await self._client.generate_content_async(prompt)
            return result.text or ""

        except Exception as exc:  # noqa: BLE001
            logger.error(f"LLM completion failed ({self.provider}): {exc}")
            raise LLMError(str(exc)) from exc

    async def complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> dict[str, Any]:
        """
        Return a parsed JSON dict. Instructs the model to emit ONLY JSON,
        strips markdown code fences defensively, and raises LLMError on
        malformed output rather than silently returning garbage.
        """
        strict_system = (
            f"{system_prompt}\n\n"
            "Respond with ONLY valid JSON. No prose, no markdown fences, no explanations."
        )
        raw = await self.complete(strict_system, user_prompt, temperature=temperature)
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error(f"Failed to parse LLM JSON output: {cleaned[:500]}")
            raise LLMError(f"Malformed JSON from LLM: {exc}") from exc


llm_service = LLMService()
