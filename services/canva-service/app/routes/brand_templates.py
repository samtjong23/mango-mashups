from fastapi import APIRouter, Depends, HTTPException, Query

from app.canva_client import CanvaAPI, CanvaNotAuthorizedError, get_canva_api
from app.models import (
    BrandTemplateDetail,
    BrandTemplateSummary,
    ListBrandTemplatesResponse,
)

router = APIRouter()


@router.get("", response_model=ListBrandTemplatesResponse)
async def list_brand_templates(
    query: str | None = Query(default=None),
    continuation: str | None = Query(default=None),
    ownership: str | None = Query(default=None),
    sort_by: str | None = Query(default=None),
    api: CanvaAPI = Depends(get_canva_api),
) -> ListBrandTemplatesResponse:
    params: dict = {}
    if query is not None:
        params["query"] = query
    if continuation is not None:
        params["continuation"] = continuation
    if ownership is not None:
        params["ownership"] = ownership
    if sort_by is not None:
        params["sort_by"] = sort_by

    try:
        resp = await api.get("/brand-templates", params=params or None)
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    items = [BrandTemplateSummary(**t) for t in data.get("items", [])]
    return ListBrandTemplatesResponse(
        items=items,
        continuation=data.get("continuation"),
    )


@router.get("/{template_id}", response_model=BrandTemplateDetail)
async def get_brand_template(
    template_id: str,
    api: CanvaAPI = Depends(get_canva_api),
) -> BrandTemplateDetail:
    try:
        resp = await api.get(f"/brand-templates/{template_id}")
    except CanvaNotAuthorizedError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    return BrandTemplateDetail(**data.get("brand_template", data))
