#!/usr/bin/env bash
# start-tunnel.sh – expose the local FastAPI backend over HTTPS using
# Cloudflare Quick Tunnel (cloudflared) for demonstration purposes.
#
# The tunnel creates a temporary *.trycloudflare.com URL that is printed
# to stdout.  Copy the URL and set it as VITE_API_BASE_URL in the React
# .env or in Render's environment variables to connect the frontend.
#
# Requirements:
#   brew install cloudflared          (macOS)
#   apt install cloudflared           (Debian/Ubuntu)
#   winget install Cloudflare.cloudflared  (Windows)
#
# Usage:
#   # Start the local FastAPI backend first (default port 8000):
#   cd backend && uvicorn app.main:app --reload
#
#   # In another terminal:
#   bash deploy/cloudflare/start-tunnel.sh
#
#   # Optional: expose a different local port
#   LOCAL_PORT=9000 bash deploy/cloudflare/start-tunnel.sh

set -euo pipefail

LOCAL_PORT="${LOCAL_PORT:-8000}"

if ! command -v cloudflared &>/dev/null; then
  echo "cloudflared is not installed."
  echo ""
  echo "Install it with:"
  echo "  macOS:   brew install cloudflared"
  echo "  Linux:   https://pkg.cloudflare.com/"
  echo "  Windows: winget install Cloudflare.cloudflared"
  exit 1
fi

echo "Starting Cloudflare Quick Tunnel → http://localhost:${LOCAL_PORT}"
echo "The public HTTPS URL will appear below (may take a few seconds)."
echo "Press Ctrl+C to stop the tunnel."
echo ""

# --no-autoupdate prevents cloudflared from prompting during CI/demos.
cloudflared tunnel --no-autoupdate --url "http://localhost:${LOCAL_PORT}"
