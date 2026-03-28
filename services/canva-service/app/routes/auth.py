import hashlib
import base64
import secrets
import time
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.canva_client import CanvaTokens, load_tokens, save_tokens, _compute_expires_at
from app.config import Settings, get_settings
from app.models import AuthCallbackResponse, AuthStatusResponse, AuthUrlResponse

router = APIRouter()

CANVA_OAUTH_SCOPES = (
    "design:content:read design:content:write design:meta:read "
    "brandtemplate:content:read brandtemplate:meta:read"
)

# In-memory store for CSRF state and PKCE code_verifier (single-process)
_pending_auth: dict[str, str] = {}  # state -> code_verifier


def _generate_pkce() -> tuple[str, str]:
    """Generate a PKCE code_verifier and code_challenge (S256)."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


@router.get("/url", response_model=AuthUrlResponse)
async def auth_url(settings: Settings = Depends(get_settings)) -> AuthUrlResponse:
    state = secrets.token_urlsafe(32)
    code_verifier, code_challenge = _generate_pkce()
    _pending_auth[state] = code_verifier

    params = urlencode(
        {
            "response_type": "code",
            "client_id": settings.CANVA_CLIENT_ID,
            "redirect_uri": settings.CANVA_REDIRECT_URI,
            "scope": CANVA_OAUTH_SCOPES,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )
    url = f"{settings.CANVA_AUTHORIZE_URL}?{params}"
    return AuthUrlResponse(auth_url=url)


@router.get("/status", response_model=AuthStatusResponse)
async def auth_status(
    settings: Settings = Depends(get_settings),
) -> AuthStatusResponse:
    tokens = load_tokens(settings)
    if tokens is None:
        return AuthStatusResponse(
            authorized=False,
            expired=False,
            message="No tokens found. Complete the OAuth flow via GET /auth/url first.",
        )

    now_ms = int(time.time() * 1000)
    expired = tokens.expires_at <= now_ms

    return AuthStatusResponse(
        authorized=True,
        expired=expired,
        expires_at=tokens.expires_at,
        scope=tokens.scope,
        message="Token expired. Will auto-refresh on next API call." if expired else "Authorized and token is valid.",
    )


@router.get("/callback", response_model=AuthCallbackResponse)
async def auth_callback(
    code: str | None = Query(default=None),
    state: str = Query(...),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthCallbackResponse:
    # Handle error responses from Canva
    if error is not None:
        _pending_auth.pop(state, None)
        raise HTTPException(
            status_code=400,
            detail=f"Canva authorization failed: {error} — {error_description or 'no details'}",
        )

    if code is None:
        _pending_auth.pop(state, None)
        raise HTTPException(status_code=400, detail="Missing authorization code")

    # Validate CSRF state and retrieve PKCE code_verifier
    if state not in _pending_auth:
        raise HTTPException(status_code=403, detail="Invalid or expired OAuth state")
    code_verifier = _pending_auth.pop(state)

    token_url = f"{settings.CANVA_API_BASE}/rest/v1/oauth/token"

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            token_url,
            auth=httpx.BasicAuth(settings.CANVA_CLIENT_ID, settings.CANVA_CLIENT_SECRET),
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.CANVA_REDIRECT_URI,
                "code_verifier": code_verifier,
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
