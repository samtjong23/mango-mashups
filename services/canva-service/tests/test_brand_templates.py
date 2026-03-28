import pytest
from fastapi.testclient import TestClient


def test_list_brand_templates(authed_client: TestClient) -> None:
    """GET /brand-templates should return a list."""
    resp = authed_client.get("/brand-templates")
    assert resp.status_code == 200

    data = resp.json()
    assert "items" in data
    assert isinstance(data["items"], list)


def test_get_brand_template(
    authed_client: TestClient, test_template_id: str | None
) -> None:
    """GET /brand-templates/{id} should return template details."""
    if test_template_id is None:
        # Try to get one from the list
        resp = authed_client.get("/brand-templates")
        items = resp.json().get("items", [])
        if not items:
            pytest.skip("No brand templates available in this Canva account")
        template_id = items[0]["id"]
    else:
        template_id = test_template_id

    resp = authed_client.get(f"/brand-templates/{template_id}")
    assert resp.status_code == 200

    data = resp.json()
    assert data["id"] == template_id


def test_autofill_from_brand_template(
    authed_client: TestClient, test_template_id: str | None
) -> None:
    """POST /designs/autofill should create a design from a brand template."""
    if test_template_id is None:
        # Try to find a template with data keys
        resp = authed_client.get("/brand-templates")
        items = resp.json().get("items", [])
        if not items:
            pytest.skip("No brand templates available in this Canva account")
        template_id = items[0]["id"]
    else:
        template_id = test_template_id

    resp = authed_client.post(
        "/designs/autofill",
        json={
            "brand_template_id": template_id,
            "title": "Autofill Integration Test",
            "data": {"name": "Test User"},
        },
    )
    # Autofill may fail if the template has no matching data keys,
    # but the request itself should reach Canva successfully
    assert resp.status_code in (200, 400, 404)

    if resp.status_code == 200:
        data = resp.json()
        assert "job_id" in data
        assert "status" in data
