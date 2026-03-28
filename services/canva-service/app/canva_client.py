import json
import os
import time
from pathlib import Path

import httpx
from fastapi import Depends
from pydantic import BaseModel

from app.config import Settings, get_settings


class CanvaTokens(BaseModel):
    access_token: str
    refresh_token: str
    expires_at: int  # epoch ms
    token_type: str | None = None
    scope: str | None = None


class CanvaNotAuthorizedError(Exception):
    """Raised when no stored Canva tokens are found."""

    def __init__(self) -> None:
        super().__init__(
            "Canva is not authorized yet. "
            "Complete the OAuth flow via GET /auth/url first."
        )


def load_tokens(settings: Settings) -> CanvaTokens | None:
    path = Path(settings.TOKEN_STORE_PATH)
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    return CanvaTokens(**data)


def save_tokens(settings: Settings, tokens: CanvaTokens) -> None:
    path = Path(settings.TOKEN_STORE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, tokens.model_dump_json(indent=2).encode())
    finally:
        os.close(fd)


async def refresh_tokens(settings: Settings, tokens: CanvaTokens) -> CanvaTokens:
    token_url = f"{settings.CANVA_API_BASE}/rest/v1/oauth/token"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            token_url,
            auth=httpx.BasicAuth(settings.CANVA_CLIENT_ID, settings.CANVA_CLIENT_SECRET),
            data={
                "grant_type": "refresh_token",
                "refresh_token": tokens.refresh_token,
            },
        )
        resp.raise_for_status()

    data = resp.json()
    new_tokens = CanvaTokens(
        access_token=data["access_token"],
        refresh_token=data.get("refresh_token", tokens.refresh_token),
        expires_at=_compute_expires_at(data.get("expires_in", 3600)),
        token_type=data.get("token_type"),
        scope=data.get("scope"),
    )
    save_tokens(settings, new_tokens)
    return new_tokens


async def get_access_token(settings: Settings) -> str:
    tokens = load_tokens(settings)
    if tokens is None:
        raise CanvaNotAuthorizedError()

    # Refresh if token expires within the next 60 seconds
    now_ms = int(time.time() * 1000)
    if tokens.expires_at - now_ms < 60_000:
        tokens = await refresh_tokens(settings, tokens)

    return tokens.access_token


def _compute_expires_at(expires_in_seconds: int) -> int:
    """Return epoch-millisecond expiry from an ``expires_in`` value in seconds."""
    return int((time.time() + expires_in_seconds) * 1000)


class CanvaAPI:
    """Thin wrapper around the Canva Connect REST API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base = f"{settings.CANVA_API_BASE}/rest/v1"

    async def _headers(self) -> dict[str, str]:
        token = await get_access_token(self._settings)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def get(self, path: str, params: dict | None = None) -> httpx.Response:
        headers = await self._headers()
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await client.get(
                f"{self._base}{path}",
                headers=headers,
                params=params,
            )

    async def post(self, path: str, json: dict | None = None) -> httpx.Response:
        headers = await self._headers()
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await client.post(
                f"{self._base}{path}",
                headers=headers,
                json=json,
            )


def get_canva_api(settings: Settings = Depends(get_settings)) -> CanvaAPI:
    return CanvaAPI(settings)
