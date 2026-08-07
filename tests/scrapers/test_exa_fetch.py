from __future__ import annotations

from backend.scrapers.exa_fetch import _parse_jina_search


def test_parse_jina_markdown_links():
    text = "[Backend Engineer](https://wellfound.com/jobs/1)\nGreat role at a startup.\n"
    items = _parse_jina_search(text, limit=5)
    assert len(items) == 1
    assert items[0]["url"] == "https://wellfound.com/jobs/1"
    assert "Backend" in items[0]["title"]
