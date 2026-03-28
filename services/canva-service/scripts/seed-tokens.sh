#!/usr/bin/env bash
# seed-tokens.sh — One-time OAuth setup that saves tokens locally for testing.
#
# Usage:
#   ./scripts/seed-tokens.sh
#
# What it does:
#   1. Starts the canva-service in Docker
#   2. Gets the OAuth URL and opens it in your browser
#   3. Waits for you to approve in Canva (the callback saves tokens automatically)
#   4. Copies the tokens from the Docker volume to ./tokens/tokens.json
#   5. Stops the service
#
# After running this once, tests can mount ./tokens/tokens.json and run without
# manual intervention. Tokens auto-refresh, so this is truly a one-time step.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_DIR="$(dirname "$SCRIPT_DIR")"
TOKENS_DIR="$SERVICE_DIR/tokens"

cd "$SERVICE_DIR"

echo "==> Building and starting canva-service..."
docker compose up -d canva-service

# Wait for the service to be healthy
echo "==> Waiting for service to be ready..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:4000/health > /dev/null 2>&1; then
        break
    fi
    if [ "$i" -eq 30 ]; then
        echo "ERROR: Service did not start within 30 seconds"
        docker compose logs canva-service
        docker compose down
        exit 1
    fi
    sleep 1
done
echo "==> Service is up."

# Check if tokens already exist
STATUS=$(curl -sf http://localhost:4000/auth/status)
AUTHORIZED=$(echo "$STATUS" | python3 -c "import sys,json; print(json.load(sys.stdin)['authorized'])" 2>/dev/null || echo "False")

if [ "$AUTHORIZED" = "True" ]; then
    echo "==> Already authorized! Extracting tokens..."
else
    # Get the OAuth URL
    AUTH_URL=$(curl -sf http://localhost:4000/auth/url | python3 -c "import sys,json; print(json.load(sys.stdin)['auth_url'])")

    echo ""
    echo "==> Opening Canva authorization in your browser..."
    echo "    URL: $AUTH_URL"
    echo ""

    # Open in default browser (macOS: open, Linux: xdg-open)
    if command -v open > /dev/null 2>&1; then
        open "$AUTH_URL"
    elif command -v xdg-open > /dev/null 2>&1; then
        xdg-open "$AUTH_URL"
    else
        echo "    Please open the URL above in your browser manually."
    fi

    echo "==> Waiting for you to approve in Canva..."
    echo "    (The callback will save tokens automatically)"
    echo ""

    # Poll /auth/status until authorized
    for i in $(seq 1 120); do
        STATUS=$(curl -sf http://localhost:4000/auth/status 2>/dev/null || echo '{}')
        AUTHORIZED=$(echo "$STATUS" | python3 -c "import sys,json; print(json.load(sys.stdin).get('authorized', False))" 2>/dev/null || echo "False")
        if [ "$AUTHORIZED" = "True" ]; then
            echo "==> Authorization successful!"
            break
        fi
        if [ "$i" -eq 120 ]; then
            echo "ERROR: Timed out waiting for authorization (2 minutes)"
            docker compose down
            exit 1
        fi
        sleep 1
    done
fi

# Extract tokens from the Docker volume to local directory
mkdir -p "$TOKENS_DIR"
CONTAINER_ID=$(docker compose ps -q canva-service)
docker cp "$CONTAINER_ID:/var/lib/canva/tokens.json" "$TOKENS_DIR/tokens.json"

echo "==> Tokens saved to $TOKENS_DIR/tokens.json"

# Stop the service
docker compose down

echo ""
echo "Done! You can now run tests with:"
echo "  docker compose run --rm test"
echo ""
echo "Tokens will auto-refresh. You should only need to run this script once."
