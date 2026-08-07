from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from backend.config import Settings, get_settings, load_settings
from backend.main import app
from backend.settings.app_settings import AppSettings, AppSettingsStore, merge_app_settings

SCHEMA = Path(__file__).resolve().parents[2] / "backend" / "db" / "schema.sql"


def test_merge_app_settings_ui_over_env():
    base = {
        "exa_api_key": "env-exa",
        "nvidia_api_key": "env-nvidia",
        "llm_provider": "nvidia",
        "summariser_enabled": True,
        "allow_keychain_platforms": False,
    }
    app_settings = AppSettings(exa_api_key="ui-exa", llm_provider="openai")
    merged = merge_app_settings(base, app_settings)
    assert merged["exa_api_key"] == "ui-exa"
    assert merged["nvidia_api_key"] == "env-nvidia"
    assert merged["llm_provider"] == "openai"


def test_enabled_platform_ids_from_ui(tmp_path):
    app = AppSettings(
        web_platforms={"wellfound": True, "indeed": False},
        linkedin_enabled=True,
    )
    ids = app.enabled_platform_ids(["wellfound", "indeed", "instahyre"])
    assert "wellfound" in ids
    assert "indeed" not in ids
    assert "linkedin" in ids


@pytest.mark.asyncio
async def test_patch_app_settings_api(tmp_path, monkeypatch):
    from backend.db.sqlite import create_memory_store

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()

    store = await create_memory_store(SCHEMA)
    settings = Settings(data_dir=tmp_path, llm_provider="noop")
    app.state.store = store
    app.state.settings = settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.patch(
            "/api/settings/app",
            json={
                "exa_api_key": "test-exa-key",
                "linkedin_enabled": True,
                "allow_keychain_platforms": True,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["exa_api_key_configured"] is True
        assert body["linkedin_enabled"] is True

    path = tmp_path / "app_settings.json"
    assert path.exists()
    saved = json.loads(path.read_text())
    assert saved["exa_api_key"] == "test-exa-key"

    get_settings.cache_clear()
    effective = load_settings()
    assert effective.exa_api_key == "test-exa-key"

    await store.close()
    get_settings.cache_clear()
