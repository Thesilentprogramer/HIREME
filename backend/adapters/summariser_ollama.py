from __future__ import annotations

import logging

from backend.adapters.summariser_local import (
    NoopSummariser,
    LocalSummariser,
    _bullet_candidates,
    _extractive_summary,
    _must_haves,
    _red_flags,
    _seniority_signal,
)
from backend.domain import JDSummary

logger = logging.getLogger(__name__)

SUM_SYSTEM = (
    "Summarise this job description in 2-4 short sentences. "
    "Focus on what they want, must-have skills, and seniority. Plain text only."
)


class OllamaSummariser:
    """SummariserPort via Ollama OpenAI-compatible API (SmolLM)."""

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434/v1",
        model: str = "smollm:1.7b",
        api_key: str = "ollama",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or "ollama"

    async def summarise(self, jd_raw: str) -> JDSummary:
        text = (jd_raw or "").strip()
        if not text:
            return JDSummary(text="", what_they_want=[], must_haves=[], red_flags=[])

        chunk = text[:2000]
        summary_text: str | None = None
        try:
            from openai import AsyncOpenAI

            client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
            resp = await client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SUM_SYSTEM},
                    {"role": "user", "content": chunk},
                ],
                temperature=0.2,
                max_tokens=200,
            )
            summary_text = (resp.choices[0].message.content or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning("ollama summarise failed (%s); extractive fallback", exc)

        if not summary_text:
            summary_text = _extractive_summary(text)

        return JDSummary(
            text=summary_text,
            what_they_want=_bullet_candidates(text, limit=3),
            must_haves=_must_haves(text),
            red_flags=_red_flags(text),
            seniority=_seniority_signal(text),
        )


async def summariser_health(base_url: str) -> dict:
    """Ping Ollama OpenAI-compatible /models."""
    import httpx

    url = base_url.rstrip("/") + "/models"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            return {"ok": resp.status_code == 200, "status_code": resp.status_code}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def build_summariser(
    provider: str,
    model: str,
    enabled: bool,
    *,
    base_url: str = "http://127.0.0.1:11434/v1",
) -> OllamaSummariser | LocalSummariser | NoopSummariser:
    if not enabled or provider == "noop":
        return NoopSummariser()
    if provider == "ollama":
        return OllamaSummariser(base_url=base_url, model=model or "smollm:1.7b")
    if provider == "local":
        return LocalSummariser(model_name=model)
    return OllamaSummariser(base_url=base_url, model=model or "smollm:1.7b")
