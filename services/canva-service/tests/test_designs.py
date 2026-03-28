from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings


def test_list_designs(authed_client: TestClient) -> None:
    """GET /designs should return a list of designs."""
    resp = authed_client.get("/designs", params={"limit": 5})
    assert resp.status_code == 200

    data = resp.json()
    assert "items" in data
    assert isinstance(data["items"], list)


def test_list_designs_with_query(authed_client: TestClient) -> None:
    """GET /designs with a search query should succeed."""
    resp = authed_client.get(
        "/designs",
        params={"query": "test", "sort_by": "modified_descending", "limit": 3},
    )
    assert resp.status_code == 200
    assert "items" in resp.json()


def test_create_design(authed_client: TestClient) -> None:
    """POST /designs should create a new design and return its ID."""
    resp = authed_client.post(
        "/designs",
        json={"title": "Integration Test Design", "design_type_name": "doc"},
    )
    assert resp.status_code in (200, 201), f"Create failed: {resp.text}"

    data = resp.json()
    assert "design_id" in data
    assert data["design_id"]


def test_get_specific_design(
    authed_client: TestClient, created_design_id: str
) -> None:
    """GET /designs/{id} should return design details."""
    resp = authed_client.get(f"/designs/{created_design_id}")
    assert resp.status_code == 200

    data = resp.json()
    assert data["id"] == created_design_id


def test_export_design_as_png(
    authed_client: TestClient, created_design_id: str, settings: Settings
) -> None:
    """POST /designs/export should export a design as PNG and save it."""
    filename = "integration_test_export.png"

    resp = authed_client.post(
        "/designs/export",
        json={"design_id": created_design_id, "filename": filename},
    )
    assert resp.status_code == 200, f"Export failed: {resp.text}"

    data = resp.json()
    assert data["status"] == "exported"
    assert data["design_id"] == created_design_id

    # Verify the file was written
    out_path = Path(data["path"])
    assert out_path.exists()
    assert out_path.stat().st_size > 0

    # Cleanup: remove the exported file
    out_path.unlink(missing_ok=True)


def test_export_rejects_path_traversal(client: TestClient) -> None:
    """POST /designs/export should reject filenames with path traversal."""
    resp = client.post(
        "/designs/export",
        json={"design_id": "fake", "filename": "../../etc/passwd"},
    )
    assert resp.status_code == 400
    assert "Invalid" in resp.json()["detail"]


def test_export_rejects_slash_in_filename(client: TestClient) -> None:
    """POST /designs/export should reject filenames with directory separators."""
    resp = client.post(
        "/designs/export",
        json={"design_id": "fake", "filename": "/tmp/evil.png"},
    )
    assert resp.status_code == 400
    assert "Invalid" in resp.json()["detail"]
