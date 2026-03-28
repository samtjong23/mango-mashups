from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.canva_client import CanvaNotAuthorizedError, get_access_token
from app.config import Settings, get_settings
from app.models import (
    CreateCardRequest,
    CreateCardResponse,
    ExportDesignRequest,
    ExportDesignResponse,
    UpdateTextRequest,
    UpdateTextResponse,
)

router = APIRouter()


async def _canva_headers(settings: Settings) -> dict[str, str]:
    try:
        token = await get_access_token(settings)
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


@router.post("/create-card", response_model=CreateCardResponse)
async def create_card(
    body: CreateCardRequest,
    settings: Settings = Depends(get_settings),
) -> CreateCardResponse:
    headers = await _canva_headers(settings)
    api_base = settings.CANVA_API_BASE

    # 1. Duplicate the template to create a new design
    async with httpx.AsyncClient() as client:
        dup_resp = await client.post(
            f"{api_base}/v1/designs",
            headers=headers,
            json={
                "design_type": {"type": "preset", "name": "doc"},
                "asset_id": body.template_id,
                "title": body.title or "Untitled Card",
            },
        )
        if dup_resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=dup_resp.status_code,
                detail=f"Failed to create design: {dup_resp.text}",
            )
        design = dup_resp.json()
        design_id: str = design["design"]["id"]

        # 2. Apply text variables via autofill
        if body.variables:
            af_resp = await client.post(
                f"{api_base}/v1/autofills",
                headers=headers,
                json={
                    "brand_template_id": body.template_id,
                    "title": body.title or "Untitled Card",
                    "data": {
                        k: {"type": "text", "text": v}
                        for k, v in body.variables.items()
                    },
                },
            )
            if af_resp.status_code not in (200, 201):
                raise HTTPException(
                    status_code=af_resp.status_code,
                    detail=f"Autofill failed: {af_resp.text}",
                )
            autofill = af_resp.json()
            design_id = autofill.get("job", {}).get("design_id", design_id)

    preview_url = design.get("design", {}).get("thumbnail", {}).get("url")
    return CreateCardResponse(
        design_id=design_id,
        preview_url=preview_url,
        status="created",
    )


@router.post("/update-text", response_model=UpdateTextResponse)
async def update_text(
    body: UpdateTextRequest,
    settings: Settings = Depends(get_settings),
) -> UpdateTextResponse:
    headers = await _canva_headers(settings)
    api_base = settings.CANVA_API_BASE

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{api_base}/v1/autofills",
            headers=headers,
            json={
                "brand_template_id": body.design_id,
                "data": {
                    k: {"type": "text", "text": v}
                    for k, v in body.variables.items()
                },
            },
        )
        if resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=resp.status_code,
                detail=f"Update text failed: {resp.text}",
            )

    return UpdateTextResponse(design_id=body.design_id, status="updated")


@router.post("/export", response_model=ExportDesignResponse)
async def export_design(
    body: ExportDesignRequest,
    settings: Settings = Depends(get_settings),
) -> ExportDesignResponse:
    headers = await _canva_headers(settings)
    api_base = settings.CANVA_API_BASE

    # 1. Request export from Canva
    async with httpx.AsyncClient() as client:
        export_resp = await client.post(
            f"{api_base}/v1/exports",
            headers=headers,
            json={
                "design_id": body.design_id,
                "format": {"type": body.format},
            },
        )
        if export_resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=export_resp.status_code,
                detail=f"Export request failed: {export_resp.text}",
            )

        export_data = export_resp.json()
        export_id = export_data["job"]["id"]

        # 2. Poll until export is ready
        download_url: str | None = None
        for _ in range(30):
            poll = await client.get(
                f"{api_base}/v1/exports/{export_id}",
                headers=headers,
            )
            poll.raise_for_status()
            poll_data = poll.json()
            if poll_data["job"]["status"] == "success":
                download_url = poll_data["job"]["urls"][0]
                break
            if poll_data["job"]["status"] == "failed":
                raise HTTPException(status_code=502, detail="Canva export failed")
            import asyncio
            await asyncio.sleep(2)

        if download_url is None:
            raise HTTPException(status_code=504, detail="Export timed out")

        # 3. Download and save
        dl = await client.get(download_url)
        dl.raise_for_status()

    export_dir = Path(settings.EXPORT_DIR)
    export_dir.mkdir(parents=True, exist_ok=True)
    out_path = export_dir / body.filename
    out_path.write_bytes(dl.content)

    return ExportDesignResponse(
        design_id=body.design_id,
        format=body.format,
        path=str(out_path),
        status="exported",
    )
