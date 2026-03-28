# canva-service

A FastAPI microservice that wraps the Canva Connect API for MangoCalf (OpenClaw bot). It handles OAuth authorization, design creation from templates, text updates via autofill, and PDF/PNG export.

## Required Environment Variables

| Variable | Description |
|----------|-------------|
| `CANVA_CLIENT_ID` | Canva app client ID |
| `CANVA_CLIENT_SECRET` | Canva app client secret |
| `CANVA_REDIRECT_URI` | OAuth callback URL (e.g. `http://localhost:4000/auth/callback`) |
| `TOKEN_STORE_PATH` | Path for persisted tokens (default: `/var/lib/canva/tokens.json`) |
| `EXPORT_DIR` | Directory for exported files (default: `/workspace/cards`) |

## Run Locally

```bash
cd services/canva-service
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
```

## Docker

```bash
docker build -t canva-service services/canva-service
docker run -p 4000:4000 \
  -e CANVA_CLIENT_ID=... \
  -e CANVA_CLIENT_SECRET=... \
  -e CANVA_REDIRECT_URI=http://localhost:4000/auth/callback \
  canva-service
```

## Initial OAuth Flow

1. `GET /auth/url` — returns an `auth_url`.
2. Open the URL in a browser and approve access in Canva.
3. Canva redirects to `/auth/callback?code=...`, which exchanges the code for tokens and saves them.
4. Subsequent API calls use the stored tokens (auto-refreshed when near expiry).

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/auth/url` | Get Canva OAuth URL |
| GET | `/auth/callback` | OAuth callback (exchange code for tokens) |
| POST | `/designs/create-card` | Create a design from a template with variables |
| POST | `/designs/update-text` | Update text fields in an existing design |
| POST | `/designs/export` | Export a design as PDF or PNG |
