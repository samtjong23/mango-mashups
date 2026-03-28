import json
import os
import time
from pathlib import Path

import httpx
from pydantic import BaseModel

from app.config import Settings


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
    token_url = f"{settings.CANVA_API_BASE}/v1/oauth/token"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": tokens.refresh_token,
                "client_id": settings.CANVA_CLIENT_ID,
                "client_secret": settings.CANVA_CLIENT_SECRET,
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
