from fastapi.testclient import TestClient

from app.config import Settings


def test_auth_url_returns_valid_url(client: TestClient, settings: Settings) -> None:
    """GET /auth/url should return a Canva OAuth URL with required params."""
    resp = client.get("/auth/url")
    assert resp.status_code == 200

    data = resp.json()
    auth_url = data["auth_url"]

    assert "canva.com" in auth_url
    assert "oauth/authorize" in auth_url
    assert settings.CANVA_CLIENT_ID in auth_url
    assert "state=" in auth_url
    assert "scope=" in auth_url
    assert "code_challenge=" in auth_url
    assert "code_challenge_method=S256" in auth_url


def test_auth_callback_rejects_invalid_state(client: TestClient) -> None:
    """GET /auth/callback with a bogus state should return 403."""
    resp = client.get("/auth/callback", params={"code": "fake", "state": "bogus"})
    assert resp.status_code == 403
    assert "Invalid" in resp.json()["detail"]


def test_auth_status_returns_state(client: TestClient) -> None:
    """GET /auth/status should return authorization state."""
    resp = client.get("/auth/status")
    assert resp.status_code == 200

    data = resp.json()
    assert "authorized" in data
    assert "message" in data
    assert isinstance(data["authorized"], bool)
