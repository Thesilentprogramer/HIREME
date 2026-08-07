from __future__ import annotations

import pytest

from backend.adapters.summariser_local import LocalSummariser, NoopSummariser, build_summariser
from backend.adapters.summariser_ollama import OllamaSummariser

FAT_JD = ("Backend role requiring Python Kafka AWS and system design. " * 25).strip()


@pytest.mark.asyncio
async def test_local_summariser_fallback():
    s = LocalSummariser(model_name="does-not-exist-model")
    s._load_attempted = True
    s._pipeline = None
    summary = await s.summarise(FAT_JD)
    assert summary.text
    assert isinstance(summary.must_haves, list)


@pytest.mark.asyncio
async def test_noop_summariser():
    s = NoopSummariser()
    summary = await s.summarise(FAT_JD)
    assert summary.text == ""


def test_build_summariser_providers():
    assert isinstance(build_summariser("noop", "x", True), NoopSummariser)
    assert isinstance(build_summariser("local", "x", False), NoopSummariser)
    assert isinstance(build_summariser("local", "x", True), LocalSummariser)
    assert isinstance(build_summariser("ollama", "smollm:1.7b", True), OllamaSummariser)
