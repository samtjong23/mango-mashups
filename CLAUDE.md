# mango-mashups

A collection of small integration microservices for the **OpenClaw** bot **MangoCalf**.

## Architecture

- Each service lives under `services/<service-name>/` with its own Dockerfile, docker-compose, and tests
- Services are Python/FastAPI microservices exposing JSON APIs
- Docker Compose is used for running services and tests

## Services

### canva-service (`services/canva-service/`)

Wraps the Canva Connect REST API (`https://api.canva.com/rest/v1/`). Capabilities:

- **OAuth** with PKCE (S256) — one-time browser approval, then auto-refreshing tokens
- **Design CRUD** — list, get, create designs
- **Brand templates** — list templates, autofill to create designs from templates
- **PNG export** — export designs and save to disk

Key files:
- `app/canva_client.py` — Token management, `CanvaAPI` helper (auth headers + base URL)
- `app/routes/auth.py` — OAuth flow with PKCE and CSRF state validation
- `app/routes/designs.py` — Design endpoints (list/get/create/autofill/export)
- `app/routes/brand_templates.py` — Brand template endpoints
- `app/models.py` — Pydantic models (`CanvaModel` base class ignores extra fields from API)
- `app/config.py` — `Settings` via pydantic-settings (reads .env)

## Development

```bash
cd services/canva-service

# First-time setup
cp .env.example .env   # fill in Canva credentials
./scripts/seed-tokens.sh  # one-time OAuth (opens browser)

# Run tests
docker compose run --rm test

# Run service
docker compose up canva-service
```

## Conventions

- **Testing**: Integration tests hit the real Canva API. Tokens are seeded once via `scripts/seed-tokens.sh` and mounted into test containers. Tests run in parallel with `pytest-xdist`.
- **Auth**: Canva OAuth authorize URL is at `https://www.canva.com/api/oauth/authorize` (separate from the API base). Token exchange uses HTTP Basic Auth. PKCE is required.
- **Models**: Models parsing Canva API responses extend `CanvaModel` (which sets `extra="ignore"`) to handle extra fields Canva may return. Canva returns `created_at`/`updated_at` as epoch integers, not ISO strings.
- **Exports**: PNG only. Canva "doc" type designs don't support PNG export — use "presentation" or other visual types.
- **Filename safety**: Export filenames are sanitized to reject path traversal (`..`, `/`, `\`).
