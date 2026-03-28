# canva-service

A FastAPI microservice that wraps the Canva Connect API for MangoCalf (OpenClaw bot). It handles OAuth authorization, design listing and creation, brand template management, autofill from templates, and PNG export.

## Required Environment Variables

| Variable | Description |
|----------|-------------|
| `CANVA_CLIENT_ID` | Canva app client ID |
| `CANVA_CLIENT_SECRET` | Canva app client secret |
| `CANVA_REDIRECT_URI` | OAuth callback URL (e.g. `http://localhost:4000/auth/callback`) |
| `TOKEN_STORE_PATH` | Path for persisted tokens (default: `/var/lib/canva/tokens.json`) |
| `EXPORT_DIR` | Directory for exported PNG files (default: `/workspace/cards`) |

## Quick Start

```bash
cd services/canva-service

# 1. Create .env with your Canva credentials
cp .env.example .env  # then fill in values

# 2. One-time OAuth setup (opens browser, saves tokens)
./scripts/seed-tokens.sh

# 3. Run tests
docker compose run --rm test

# 4. Start the service
docker compose up canva-service
```

## Docker

```bash
# Run the service
docker compose up canva-service

# Run tests (requires seeded tokens)
docker compose run --rm test
```

## OAuth Flow

### Initial Setup (one-time)

Run `./scripts/seed-tokens.sh` which automates the full OAuth flow:

1. Starts the service in Docker
2. Opens the Canva authorization URL in your browser
3. Waits for you to approve access
4. Saves tokens to `./tokens/tokens.json`
5. Stops the service

After this, tokens auto-refresh on every API call. You should never need to re-authorize unless you revoke the app in Canva.

### How it works

- `GET /auth/url` — builds a Canva OAuth URL with CSRF `state`
- `GET /auth/callback` — exchanges the authorization code for tokens via HTTP Basic Auth
- `GET /auth/status` — check if tokens exist and whether they're expired
- Token refresh happens automatically when tokens are within 60s of expiry

## API Endpoints

### Auth

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/auth/url` | Get Canva OAuth URL (includes CSRF state) |
| GET | `/auth/status` | Check authorization status and token validity |
| GET | `/auth/callback` | OAuth callback (exchange code for tokens) |

### Designs

| Method | Path | Description |
|--------|------|-------------|
| GET | `/designs` | List designs (supports `query`, `ownership`, `sort_by`, `continuation`, `limit`) |
| GET | `/designs/{design_id}` | Get a specific design |
| POST | `/designs` | Create a new design (optionally from an asset) |
| POST | `/designs/autofill` | Create a design from a brand template with variable substitution |
| POST | `/designs/export` | Export a design as PNG and save to disk |

### Brand Templates

| Method | Path | Description |
|--------|------|-------------|
| GET | `/brand-templates` | List brand templates (supports `query`, `continuation`, `ownership`, `sort_by`) |
| GET | `/brand-templates/{template_id}` | Get brand template details and dataset keys |

## Workflows

### View Existing Designs

```bash
# List all designs
curl http://localhost:4000/designs

# Search designs
curl "http://localhost:4000/designs?query=invoice&sort_by=modified_descending"

# Get a specific design
curl http://localhost:4000/designs/DESIGN_ID
```

### Create a New Design

```bash
curl -X POST http://localhost:4000/designs \
  -H "Content-Type: application/json" \
  -d '{"title": "My Design", "design_type_name": "doc"}'
```

### Create from Brand Template (Autofill)

```bash
# 1. List available brand templates
curl http://localhost:4000/brand-templates

# 2. View template details and available data keys
curl http://localhost:4000/brand-templates/TEMPLATE_ID

# 3. Create a design by filling in template variables
curl -X POST http://localhost:4000/designs/autofill \
  -H "Content-Type: application/json" \
  -d '{"brand_template_id": "TEMPLATE_ID", "title": "March Card", "data": {"name": "Alice", "date": "2026-03-28"}}'
```

### Export as PNG

```bash
curl -X POST http://localhost:4000/designs/export \
  -H "Content-Type: application/json" \
  -d '{"design_id": "DESIGN_ID", "filename": "card.png"}'
```

### Check Auth Status (for OpenClaw)

```bash
curl http://localhost:4000/auth/status
# {"authorized": true, "expired": false, "expires_at": 1711612800000, "message": "Authorized and token is valid."}
```

## Testing

Tests run in Docker with `pytest-xdist` for parallel execution.

```bash
# One-time: seed tokens
./scripts/seed-tokens.sh

# Run all tests
docker compose run --rm test
```

Tests that require Canva API access will fail (not skip) if tokens haven't been seeded — this ensures you don't accidentally ship with untested endpoints.
