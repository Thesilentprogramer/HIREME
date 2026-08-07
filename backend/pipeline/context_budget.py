from __future__ import annotations


def budget_text(chunks: list[str], *, max_chars: int = 3500) -> str:
    """Collapse research snippets under a hard character budget (token proxy)."""
    parts: list[str] = []
    used = 0
    for raw in chunks:
        chunk = (raw or "").strip()
        if not chunk:
            continue
        remaining = max_chars - used
        if remaining <= 0:
            break
        if len(chunk) > remaining:
            chunk = chunk[: remaining - 1] + "…"
        parts.append(chunk)
        used += len(chunk) + 2  # separator
    return "\n\n---\n\n".join(parts)


def prefer_jd_blurb(jd_summary: str | None, jd_raw: str, *, max_chars: int = 800) -> str:
    """Prefer short summary over full JD for enrich prompts."""
    if jd_summary and jd_summary.strip():
        text = jd_summary.strip()
    else:
        text = (jd_raw or "").strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1] + "…"


def clip_page(text: str, *, max_chars: int = 500) -> str:
    t = (text or "").strip()
    if len(t) <= max_chars:
        return t
    return t[: max_chars - 1] + "…"
