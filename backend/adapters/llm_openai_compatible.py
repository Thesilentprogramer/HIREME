from __future__ import annotations

import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)


class OpenAICompatibleLlm:
    """OpenAI SDK against any compatible base_url (NVIDIA NIM, OpenAI, Groq, …)."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        if not self.api_key:
            logger.warning("LLM API key missing; returning empty JSON")
            return {}

        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise RuntimeError("openai package required for LlmPort") from exc

        client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        resp = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or "{}"
        return _safe_json(content)


class NoopLlm:
    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        _ = system, user
        return {}


def build_llm(
    provider: str,
    *,
    nvidia_api_key: str = "",
    openai_api_key: str = "",
    llm_model: str = "",
    llm_base_url: str = "",
) -> OpenAICompatibleLlm | NoopLlm:
    provider = (provider or "nvidia").lower()
    if provider in {"noop", "none", "disabled"}:
        return NoopLlm()

    # NVIDIA NIM is OpenAI-compatible
    if provider == "nvidia":
        return OpenAICompatibleLlm(
            api_key=nvidia_api_key,
            base_url=llm_base_url or "https://integrate.api.nvidia.com/v1",
            model=llm_model or "meta/llama-3.1-8b-instruct",
        )
    if provider == "openai":
        return OpenAICompatibleLlm(
            api_key=openai_api_key or nvidia_api_key,
            base_url=llm_base_url or "https://api.openai.com/v1",
            model=llm_model or "gpt-4o-mini",
        )
    if provider == "groq":
        return OpenAICompatibleLlm(
            api_key=openai_api_key or nvidia_api_key,
            base_url=llm_base_url or "https://api.groq.com/openai/v1",
            model=llm_model or "llama-3.1-8b-instant",
        )
    # Fallback: treat as OpenAI-compatible with provided base_url
    return OpenAICompatibleLlm(
        api_key=nvidia_api_key or openai_api_key,
        base_url=llm_base_url or "https://integrate.api.nvidia.com/v1",
        model=llm_model or "meta/llama-3.1-8b-instruct",
    )


def _safe_json(content: str) -> dict[str, Any]:
    try:
        data = json.loads(content)
        return data if isinstance(data, dict) else {"value": data}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else {"value": data}
            except json.JSONDecodeError:
                pass
        return {"raw": content}
