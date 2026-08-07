from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from backend.profile.models import UserProfile
from backend.vectors.embedder import cosine_similarity, embed_texts

logger = logging.getLogger(__name__)


class VectorStore:
    """Lightweight vector index persisted as JSON (LanceDB-compatible upgrade path)."""

    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "vectors" / "index.json"
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._items: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._items = data
        except (json.JSONDecodeError, OSError):
            logger.warning("corrupt vector index, starting fresh")

    def _save(self) -> None:
        self._path.write_text(json.dumps(self._items, indent=2), encoding="utf-8")

    async def upsert_profile(
        self, profile: UserProfile, *, api_key: str
    ) -> list[float]:
        text = " ".join(
            [
                profile.summary,
                " ".join(profile.skills),
                " ".join(profile.roles),
                " ".join(profile.keywords),
                profile.resume_text[:8000],
            ]
        ).strip()
        vecs = await embed_texts([text], api_key=api_key)
        vec = vecs[0] if vecs else []
        self._items["profile"] = {"id": "profile", "text": text[:500], "vector": vec}
        self._save()
        return vec

    async def upsert_lead(
        self, lead_id: str, jd_text: str, *, api_key: str
    ) -> list[float]:
        vecs = await embed_texts([jd_text[:8000]], api_key=api_key)
        vec = vecs[0] if vecs else []
        self._items[lead_id] = {"id": lead_id, "text": jd_text[:200], "vector": vec}
        self._save()
        return vec

    def get_profile_vector(self) -> list[float]:
        row = self._items.get("profile") or {}
        return list(row.get("vector") or [])

    async def score_hit(
        self, hit: dict[str, Any], profile: UserProfile, *, api_key: str
    ) -> float:
        profile_vec = self.get_profile_vector()
        if not profile_vec:
            profile_vec = await self.upsert_profile(profile, api_key=api_key)

        jd = " ".join(
            str(hit.get(k) or "")
            for k in ("role", "title", "company", "jd_raw", "description", "location")
        )
        vecs = await embed_texts([jd[:8000]], api_key=api_key)
        hit_vec = vecs[0] if vecs else []
        sim = cosine_similarity(profile_vec, hit_vec)
        return round(max(0.0, min(1.0, sim)) * 100, 1)
