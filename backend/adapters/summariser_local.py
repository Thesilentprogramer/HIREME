from __future__ import annotations

import logging
import re

from backend.domain import JDSummary

logger = logging.getLogger(__name__)


class LocalSummariser:
    """
    Local SummariserPort adapter.

    Tries transformers pipeline when available; otherwise falls back to a
    deterministic extractive summary so intake works without heavy deps.
    """

    def __init__(self, model_name: str = "facebook/bart-large-cnn") -> None:
        self.model_name = model_name
        self._pipeline = None
        self._load_attempted = False

    def _ensure_pipeline(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        try:
            from transformers import pipeline  # type: ignore[import-untyped]

            self._pipeline = pipeline("summarization", model=self.model_name)
            logger.info("loaded local summariser model %s", self.model_name)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "transformers unavailable (%s); using extractive fallback",
                exc,
            )
            self._pipeline = None

    async def summarise(self, jd_raw: str) -> JDSummary:
        self._ensure_pipeline()
        text = (jd_raw or "").strip()
        if not text:
            return JDSummary(text="", what_they_want=[], must_haves=[], red_flags=[])

        if self._pipeline is not None:
            try:
                # Truncate to model-friendly length
                chunk = text[:3000]
                out = self._pipeline(
                    chunk,
                    max_length=120,
                    min_length=30,
                    do_sample=False,
                )
                summary_text = out[0]["summary_text"]
            except Exception as exc:  # noqa: BLE001
                logger.warning("model summarise failed: %s; falling back", exc)
                summary_text = _extractive_summary(text)
        else:
            summary_text = _extractive_summary(text)

        what = _bullet_candidates(text, limit=3)
        must = _must_haves(text)
        flags = _red_flags(text)
        seniority = _seniority_signal(text)

        return JDSummary(
            text=summary_text,
            what_they_want=what,
            must_haves=must,
            red_flags=flags,
            seniority=seniority,
        )


class NoopSummariser:
    """SummariserPort that returns empty summary — useful for tests / disabled mode."""

    async def summarise(self, jd_raw: str) -> JDSummary:
        return JDSummary(text="", what_they_want=[], must_haves=[], red_flags=[])


def build_summariser(
    provider: str,
    model: str,
    enabled: bool,
    *,
    base_url: str = "http://127.0.0.1:11434/v1",
) -> LocalSummariser | NoopSummariser:
    """Backward-compatible factory — prefer backend.adapters.summariser_ollama.build_summariser."""
    if not enabled or provider == "noop":
        return NoopSummariser()
    if provider == "ollama":
        # Lazy import to avoid circular dependency for callers of local factory
        from backend.adapters.summariser_ollama import OllamaSummariser

        return OllamaSummariser(base_url=base_url, model=model or "smollm:1.7b")  # type: ignore[return-value]
    if provider == "local":
        return LocalSummariser(model_name=model)
    return LocalSummariser(model_name=model)


def _extractive_summary(text: str, max_sentences: int = 3) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    return " ".join(sentences[:max_sentences]) if sentences else text[:400]


def _bullet_candidates(text: str, limit: int = 3) -> list[str]:
    bullets = re.findall(r"^[\-\*•]\s+(.+)$", text, re.MULTILINE)
    if bullets:
        return [b.strip()[:120] for b in bullets[:limit]]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip()[:120] for s in sentences if len(s.strip()) > 30][:limit]


def _must_haves(text: str) -> list[str]:
    skills = re.findall(
        r"\b(Python|Go|Golang|Rust|Java|TypeScript|React|Kafka|Kubernetes|AWS|SQL|Redis)\b",
        text,
        re.IGNORECASE,
    )
    seen: list[str] = []
    for s in skills:
        key = s.lower()
        if key not in {x.lower() for x in seen}:
            seen.append(s)
    return seen[:8]


def _red_flags(text: str) -> list[str]:
    flags: list[str] = []
    lower = text.lower()
    if "unlimited pto" in lower:
        flags.append("unlimited PTO (often unused)")
    if re.search(r"\b10\+?\s*years\b", lower):
        flags.append("very high experience bar")
    if "rockstar" in lower or "ninja" in lower:
        flags.append("buzzword-heavy posting")
    return flags


def _seniority_signal(text: str) -> str | None:
    lower = text.lower()
    if "staff" in lower or "principal" in lower:
        return "staff+"
    if "senior" in lower or "sde-3" in lower or "sde3" in lower:
        return "senior"
    if "sde-2" in lower or "sde2" in lower or "mid-level" in lower:
        return "mid"
    if "junior" in lower or "sde-1" in lower or "intern" in lower:
        return "junior"
    return None
