from fastapi import FastAPI

from app.routes import auth, designs

app = FastAPI(
    title="Canva Service",
    description="MangoCalf integration service for the Canva Connect API.",
    version="0.1.0",
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(designs.router, prefix="/designs", tags=["designs"])


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
