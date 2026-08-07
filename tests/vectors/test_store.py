from __future__ import annotations

import pytest

from backend.vectors.embedder import _bag_of_words_vec, cosine_similarity


@pytest.mark.asyncio
async def test_vector_store_score_fallback():
    from backend.profile.models import UserProfile
    from backend.vectors.store import VectorStore
    from pathlib import Path
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        store = VectorStore(Path(tmp))
        profile = UserProfile(skills=["Python", "Kafka"], roles=["Backend Engineer"], summary="backend")
        await store.upsert_profile(profile, api_key="")
        hit = {"role": "Backend Engineer", "company": "Acme", "jd_raw": "Python Kafka distributed systems"}
        score = await store.score_hit(hit, profile, api_key="")
        assert score >= 0
