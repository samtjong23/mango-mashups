import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Load settings from environment (passed in via docker compose .env)."""
    return Settings()


@pytest.fixture(scope="session")
def client() -> TestClient:
    """Synchronous test client for the FastAPI app."""
    return TestClient(app)


@pytest.fixture(scope="session")
def authed_client(client: TestClient, settings: Settings) -> TestClient:
    """Ensure OAuth tokens exist before running tests.

    Tokens should be seeded via scripts/seed-tokens.sh and mounted
    into the container at TOKEN_STORE_PATH.
    """
    from pathlib import Path

    token_path = Path(settings.TOKEN_STORE_PATH)
    if not token_path.exists():
        pytest.fail(
            "No tokens found at TOKEN_STORE_PATH. Run the seed script first:\n"
            "  ./scripts/seed-tokens.sh\n"
            "This is a one-time setup that saves tokens for all future test runs."
        )
    return client


@pytest.fixture(scope="session")
def test_template_id() -> str | None:
    """Optional brand template ID for template-specific tests."""
    return os.environ.get("CANVA_TEST_TEMPLATE_ID")


@pytest.fixture(scope="session")
def created_design_id(authed_client: TestClient) -> str:
    """Create a design once, shared across all tests that need a real design_id."""
    resp = authed_client.post(
        "/designs",
        json={"title": "Shared Test Design", "design_type_name": "presentation"},
    )
    assert resp.status_code == 200, f"Failed to create test design: {resp.text}"
    design_id = resp.json()["design_id"]
    yield design_id
