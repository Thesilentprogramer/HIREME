"""Job Intelligence OS — FastAPI sidecar."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.adapters.llm_openai_compatible import build_llm
from backend.adapters.summariser_ollama import build_summariser
from backend.api.routes import router
from backend.config import load_settings
from backend.db.sqlite import SqliteLeadStore
from backend.email.gmail import GmailClient
from backend.scrapers.agent_reach import CliAgentReachClient
from backend.scheduler.service import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = load_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    store = SqliteLeadStore(settings.db_path)
    await store.connect()
    await store.migrate(Path(__file__).parent / "db" / "schema.sql")
    app.state.store = store
    app.state.settings = settings
    app.state.agent_reach = CliAgentReachClient()
    app.state.llm = build_llm(
        settings.llm_provider,
        nvidia_api_key=settings.nvidia_api_key,
        openai_api_key=settings.openai_api_key,
        llm_model=settings.llm_model,
        llm_base_url=settings.llm_base_url,
    )
    app.state.summariser = build_summariser(
        settings.summariser_provider,
        settings.summariser_model,
        settings.summariser_enabled,
        base_url=settings.summariser_base_url,
    )
    app.state.gmail = GmailClient(
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        redirect_uri=settings.google_redirect_uri,
        token_path=settings.gmail_token_path,
    )
    start_scheduler(app)
    yield
    shutdown_scheduler()
    await store.close()


app = FastAPI(title="Job Intelligence OS", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # "*" + credentials is invalid CORS; list explicit UI origins instead
    allow_origins=[
        "http://127.0.0.1:1420",
        "http://localhost:1420",
        "tauri://localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


def run() -> None:
    import uvicorn

    settings = load_settings()
    uvicorn.run(
        "backend.main:app",
        host=settings.sidecar_host,
        port=settings.sidecar_port,
        reload=False,
    )


if __name__ == "__main__":
    run()
