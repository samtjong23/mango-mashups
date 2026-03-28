import asyncio
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.canva_client import CanvaAPI, CanvaNotAuthorizedError, get_canva_api
from app.config import Settings, get_settings
from app.models import (
    AutofillRequest,
    AutofillResponse,
    CreateDesignRequest,
    CreateDesignResponse,
    DesignSummary,
    ExportDesignRequest,
    ExportDesignResponse,
    ListDesignsResponse,
)

router = APIRouter()


def _safe_filename(raw: str) -> str:
    """Sanitize an export filename to prevent path traversal."""
    if ".." in raw or "/" in raw or "\\" in raw:
        raise HTTPException(status_code=400, detail="Invalid filename")
    name = raw.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not name.lower().endswith(".png"):
        name = f"{name}.png"
    return name


# ---------- List designs ----------

@router.get("", response_model=ListDesignsResponse)
async def list_designs(
    query: str | None = Query(default=None, max_length=255),
    continuation: str | None = Query(default=None),
    ownership: str | None = Query(default=None),
    sort_by: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=100),
    api: CanvaAPI = Depends(get_canva_api),
) -> ListDesignsResponse:
    params: dict = {}
    if query is not None:
        params["query"] = query
    if continuation is not None:
        params["continuation"] = continuation
    if ownership is not None:
        params["ownership"] = ownership
    if sort_by is not None:
        params["sort_by"] = sort_by
    if limit is not None:
        params["limit"] = limit

    try:
        resp = await api.get("/designs", params=params or None)
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    items = [DesignSummary(**item) for item in data.get("items", [])]
    return ListDesignsResponse(
        items=items,
        continuation=data.get("continuation"),
    )


# ---------- Get a specific design ----------

@router.get("/{design_id}", response_model=DesignSummary)
async def get_design(
    design_id: str,
    api: CanvaAPI = Depends(get_canva_api),
) -> DesignSummary:
    try:
        resp = await api.get(f"/designs/{design_id}")
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    design = resp.json().get("design", resp.json())
    return DesignSummary(**design)


# ---------- Create a new design ----------

@router.post("", response_model=CreateDesignResponse)
async def create_design(
    body: CreateDesignRequest,
    api: CanvaAPI = Depends(get_canva_api),
) -> CreateDesignResponse:
    payload: dict = {
        "design_type": {"type": "preset", "name": body.design_type_name},
        "title": body.title,
    }
    if body.asset_id is not None:
        payload["asset_id"] = body.asset_id

    try:
        resp = await api.post("/designs", json=payload)
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code not in (200, 201):
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    design = data.get("design", data)
    urls = design.get("urls", {})
    return CreateDesignResponse(
        design_id=design.get("id", design.get("design_id", "")),
        edit_url=urls.get("edit_url"),
        view_url=urls.get("view_url"),
    )


# ---------- Create design from brand template (autofill) ----------

@router.post("/autofill", response_model=AutofillResponse)
async def autofill_design(
    body: AutofillRequest,
    api: CanvaAPI = Depends(get_canva_api),
) -> AutofillResponse:
    payload: dict = {
        "brand_template_id": body.brand_template_id,
        "data": {
            k: {"type": "text", "text": v}
            for k, v in body.data.items()
        },
    }
    if body.title is not None:
        payload["title"] = body.title

    try:
        resp = await api.post("/autofills", json=payload)
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code not in (200, 201):
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    job = resp.json().get("job", {})
    return AutofillResponse(
        job_id=job.get("id", ""),
        design_id=job.get("result", {}).get("design", {}).get("id"),
        status=job.get("status", "in_progress"),
    )


# ---------- Export design as PNG ----------

@router.post("/export", response_model=ExportDesignResponse)
async def export_design(
    body: ExportDesignRequest,
    api: CanvaAPI = Depends(get_canva_api),
    settings: Settings = Depends(get_settings),
) -> ExportDesignResponse:
    safe_name = _safe_filename(body.filename)

    try:
        resp = await api.post(
            "/exports",
            json={
                "design_id": body.design_id,
                "format": {"type": "png"},
            },
        )
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code not in (200, 201):
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    export_id = resp.json()["job"]["id"]

    # Poll until export is ready
    download_url: str | None = None
    for _ in range(30):
        try:
            poll = await api.get(f"/exports/{export_id}")
        except CanvaNotAuthorizedError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

        if poll.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"Export poll failed: {poll.text}",
            )
        poll_data = poll.json()
        status = poll_data["job"]["status"]

        if status == "success":
            download_url = poll_data["job"]["urls"][0]
            break
        if status == "failed":
            error = poll_data["job"].get("error", {})
            raise HTTPException(
                status_code=502,
                detail=f"Canva export failed: {error.get('message', 'unknown error')}",
            )
        await asyncio.sleep(2)

    if download_url is None:
        raise HTTPException(status_code=504, detail="Export timed out")

    # Download the file
    async with httpx.AsyncClient(timeout=60.0) as client:
        dl = await client.get(download_url)
        dl.raise_for_status()

    export_dir = Path(settings.EXPORT_DIR)
    export_dir.mkdir(parents=True, exist_ok=True)
    out_path = export_dir / safe_name
    out_path.write_bytes(dl.content)

    return ExportDesignResponse(
        design_id=body.design_id,
        path=str(out_path),
        status="exported",
    )
