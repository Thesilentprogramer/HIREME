"""Stub embedder for v0.4 LanceDB fit scoring."""

from __future__ import annotations


class LocalEmbedder:
    """Placeholder — returns empty vectors until fit scoring lands."""

    async def embed(self, text: str) -> list[float]:
        _ = text
        return []
