from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.canva_client import CanvaTokens, save_tokens, _compute_expires_at
from app.config import Settings, get_settings
from app.models import AuthCallbackResponse, AuthUrlResponse

router = APIRouter()

CANVA_OAUTH_SCOPES = "design:content:read design:content:write design:meta:read"


@router.get("/url", response_model=AuthUrlResponse)
async def auth_url(settings: Settings = Depends(get_settings)) -> AuthUrlResponse:
    params = urlencode(
        {
            "response_type": "code",
            "client_id": settings.CANVA_CLIENT_ID,
            "redirect_uri": settings.CANVA_REDIRECT_URI,
            "scope": CANVA_OAUTH_SCOPES,
        }
    )
    url = f"{settings.CANVA_API_BASE}/v1/oauth/authorize?{params}"
    return AuthUrlResponse(auth_url=url)


@router.get("/callback", response_model=AuthCallbackResponse)
async def auth_callback(
    code: str = Query(...),
    state: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthCallbackResponse:
    token_url = f"{settings.CANVA_API_BASE}/v1/oauth/token"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": settings.CANVA_CLIENT_ID,
                "client_secret": settings.CANVA_CLIENT_SECRET,
                "redirect_uri": settings.CANVA_REDIRECT_URI,
            },
        )

    if resp.status_code != 200:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"Canva token exchange failed: {resp.text}",
        )

    data = resp.json()
    tokens = CanvaTokens(
        access_token=data["access_token"],
        refresh_token=data["refresh_token"],
        expires_at=_compute_expires_at(data.get("expires_in", 3600)),
        token_type=data.get("token_type"),
        scope=data.get("scope"),
    )
    save_tokens(settings, tokens)

    return AuthCallbackResponse(
        status="ok",
        message="Canva authorization successful. Tokens saved.",
    )
