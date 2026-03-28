from fastapi import FastAPI

from app.routes import auth, brand_templates, designs

app = FastAPI(
    title="Canva Service",
    description="MangoCalf integration service for the Canva Connect API.",
    version="0.2.0",
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(designs.router, prefix="/designs", tags=["designs"])
app.include_router(
    brand_templates.router, prefix="/brand-templates", tags=["brand-templates"]
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
