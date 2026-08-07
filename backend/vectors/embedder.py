from __future__ import annotations

import logging
import math
import re
from typing import Literal, Sequence

import httpx

logger = logging.getLogger(__name__)

EMBED_MODEL = "nvidia/nv-embedqa-e5-v5"
EMBED_URL = "https://integrate.api.nvidia.com/v1/embeddings"
# Character budget well under 8192-token limit; API truncates with truncate=END
MAX_CHARS = 6000


async def embed_texts(
    texts: Sequence[str],
    *,
    api_key: str,
    base_url: str = EMBED_URL,
    input_type: Literal["query", "passage"] = "passage",
) -> list[list[float]]:
    if not texts:
        return []

    cleaned = [(t or "").strip()[:MAX_CHARS] or " " for t in texts]

    if not api_key:
        return [_bag_of_words_vec(t) for t in cleaned]

    payload = {
        "input": cleaned,
        "model": EMBED_MODEL,
        "input_type": input_type,
        "encoding_format": "float",
        "truncate": "END",
    }
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(base_url, json=payload, headers=headers)
            if resp.status_code >= 400:
                body = resp.text[:500]
                logger.warning(
                    "embedding API %s: %s — falling back to bag-of-words",
                    resp.status_code,
                    body,
                )
                return [_bag_of_words_vec(t) for t in cleaned]
            data = resp.json()
        rows = data.get("data") or []
        return [row["embedding"] for row in sorted(rows, key=lambda r: r.get("index", 0))]
    except Exception as exc:  # noqa: BLE001
        logger.warning("embedding API failed, using bag-of-words fallback: %s", exc)
        return [_bag_of_words_vec(t) for t in cleaned]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _bag_of_words_vec(text: str, dim: int = 256) -> list[float]:
    vec = [0.0] * dim
    for token in re.findall(r"[a-zA-Z+#.]{2,}", text.lower()):
        vec[hash(token) % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]
