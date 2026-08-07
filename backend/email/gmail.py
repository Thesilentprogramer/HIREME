from __future__ import annotations

import json
import logging
import secrets
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

GMAIL_SCOPES = "https://www.googleapis.com/auth/gmail.readonly"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailClient:
    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        token_path: Path,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.token_path = token_path
        self._pending_states: dict[str, str] = {}

    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def is_connected(self) -> bool:
        return self._load_tokens().get("refresh_token") is not None

    def auth_url(self) -> tuple[str, str]:
        state = secrets.token_urlsafe(16)
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": GMAIL_SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
        self._pending_states[state] = state
        return url, state

    async def exchange_code(self, code: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                TOKEN_URL,
                data={
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        data["obtained_at"] = datetime.now(timezone.utc).isoformat()
        self._save_tokens(data)
        return data

    async def _access_token(self) -> str:
        tokens = self._load_tokens()
        access = tokens.get("access_token")
        if access and not self._is_expired(tokens):
            return access
        refresh = tokens.get("refresh_token")
        if not refresh:
            raise RuntimeError("Gmail not connected")
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                TOKEN_URL,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": refresh,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        tokens.update(data)
        tokens["obtained_at"] = datetime.now(timezone.utc).isoformat()
        self._save_tokens(tokens)
        return tokens["access_token"]

    async def list_recent_messages(self, max_results: int = 20) -> list[dict[str, Any]]:
        token = await self._access_token()
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{GMAIL_API}/messages",
                params={"maxResults": max_results, "q": "newer_than:30d"},
                headers=headers,
            )
            resp.raise_for_status()
            payload = resp.json()
        messages = []
        for item in payload.get("messages") or []:
            detail = await self.get_message(item["id"])
            if detail:
                messages.append(detail)
        return messages

    async def get_message(self, msg_id: str) -> dict[str, Any] | None:
        token = await self._access_token()
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{GMAIL_API}/messages/{msg_id}",
                params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]},
                headers=headers,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
        headers_map = {
            h["name"].lower(): h["value"]
            for h in data.get("payload", {}).get("headers", [])
        }
        return {
            "id": data.get("id"),
            "thread_id": data.get("threadId"),
            "snippet": data.get("snippet", ""),
            "from": headers_map.get("from", ""),
            "subject": headers_map.get("subject", ""),
            "date": headers_map.get("date", ""),
        }

    def _load_tokens(self) -> dict[str, Any]:
        if not self.token_path.exists():
            return {}
        try:
            return json.loads(self.token_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _save_tokens(self, data: dict[str, Any]) -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.token_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @staticmethod
    def _is_expired(tokens: dict[str, Any]) -> bool:
        expires_in = tokens.get("expires_in")
        obtained = tokens.get("obtained_at")
        if not expires_in or not obtained:
            return False
        try:
            ts = datetime.fromisoformat(obtained)
            age = (datetime.now(timezone.utc) - ts).total_seconds()
            return age > float(expires_in) - 60
        except ValueError:
            return False
