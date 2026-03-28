from typing import Literal

from pydantic import BaseModel


# --- Auth ---

class AuthUrlResponse(BaseModel):
    auth_url: str


class AuthCallbackResponse(BaseModel):
    status: str
    message: str


# --- Designs ---

class CreateCardRequest(BaseModel):
    template_id: str
    title: str | None = None
    variables: dict[str, str]


class CreateCardResponse(BaseModel):
    design_id: str
    preview_url: str | None = None
    status: str = "created"


class UpdateTextRequest(BaseModel):
    design_id: str
    variables: dict[str, str]


class UpdateTextResponse(BaseModel):
    design_id: str
    status: str = "updated"


class ExportDesignRequest(BaseModel):
    design_id: str
    format: Literal["pdf", "png"] = "pdf"
    filename: str


class ExportDesignResponse(BaseModel):
    design_id: str
    format: str
    path: str
    status: str = "exported"
