from pydantic import BaseModel, ConfigDict


class CanvaModel(BaseModel):
    """Base for models that parse Canva API responses (allows extra fields)."""
    model_config = ConfigDict(extra="ignore")


# --- Auth ---

class AuthUrlResponse(BaseModel):
    auth_url: str


class AuthCallbackResponse(BaseModel):
    status: str
    message: str


class AuthStatusResponse(BaseModel):
    authorized: bool
    expired: bool
    expires_at: int | None = None
    scope: str | None = None
    message: str


# --- Designs: List / Get ---

class DesignOwner(CanvaModel):
    user_id: str | None = None
    team_id: str | None = None


class DesignThumbnail(CanvaModel):
    width: int | None = None
    height: int | None = None
    url: str | None = None


class DesignUrls(CanvaModel):
    edit_url: str | None = None
    view_url: str | None = None


class DesignSummary(CanvaModel):
    id: str
    title: str | None = None
    owner: DesignOwner | None = None
    thumbnail: DesignThumbnail | None = None
    urls: DesignUrls | None = None
    created_at: int | str | None = None
    updated_at: int | str | None = None


class ListDesignsResponse(BaseModel):
    items: list[DesignSummary]
    continuation: str | None = None


# --- Designs: Create ---

class CreateDesignRequest(BaseModel):
    title: str
    design_type_name: str = "doc"
    asset_id: str | None = None


class CreateDesignResponse(BaseModel):
    design_id: str
    edit_url: str | None = None
    view_url: str | None = None


# --- Designs: Autofill (create from brand template) ---

class AutofillRequest(BaseModel):
    brand_template_id: str
    title: str | None = None
    data: dict[str, str]


class AutofillResponse(BaseModel):
    job_id: str
    design_id: str | None = None
    status: str


# --- Designs: Export (PNG only) ---

class ExportDesignRequest(BaseModel):
    design_id: str
    filename: str


class ExportDesignResponse(BaseModel):
    design_id: str
    path: str
    status: str = "exported"


# --- Brand Templates ---

class BrandTemplateSummary(CanvaModel):
    id: str
    title: str | None = None
    created_at: int | str | None = None
    updated_at: int | str | None = None


class ListBrandTemplatesResponse(BaseModel):
    items: list[BrandTemplateSummary]
    continuation: str | None = None


class BrandTemplateDetail(CanvaModel):
    id: str
    title: str | None = None
    created_at: int | str | None = None
    updated_at: int | str | None = None
    data: dict | None = None
