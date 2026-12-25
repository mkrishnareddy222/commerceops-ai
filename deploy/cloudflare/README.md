# Cloudflare Quick Tunnel — local HTTPS for demonstration

`start-tunnel.sh` wraps `cloudflared tunnel` to give the local FastAPI backend
a public HTTPS URL without any Cloudflare account or DNS configuration.

## When to use this

Use it when you want to demonstrate the React frontend on Render talking to a
backend running on your laptop — for example when the Render free tier puts
the backend to sleep and you want zero cold-start latency for a live demo.

## Steps

1. Install `cloudflared`:

   | OS | Command |
   |---|---|
   | macOS | `brew install cloudflared` |
   | Debian/Ubuntu | `apt install cloudflared` |
   | Windows | `winget install Cloudflare.cloudflared` |

2. Start the backend locally:
   ```bash
   cd backend
   uvicorn app.main:app --reload
   ```

3. In a second terminal, start the tunnel:
   ```bash
   bash deploy/cloudflare/start-tunnel.sh
   ```
   The tunnel prints a URL like `https://random-name.trycloudflare.com`.

4. Update the frontend to use that URL.

   **Local dev** – add or update `.env`:
   ```dotenv
   VITE_API_BASE_URL=https://random-name.trycloudflare.com
   ```

   **Render static site** – go to the `commerceops-frontend` service in the
   Render dashboard → Environment → edit `VITE_API_BASE_URL` → trigger a
   manual deploy.

5. The backend also needs CORS updated to allow the Render frontend origin.
   Add it to the `CORS_ORIGINS` environment variable in the Render backend
   service (comma-separated).

## Notes

- Quick Tunnel URLs are **temporary** and change every time you restart
  `cloudflared`. They are only suitable for demos and local testing.
- API keys and credentials are never transmitted through the tunnel URL itself;
  they remain in the browser's session storage and are sent as Bearer tokens.
- For a stable public URL, use a [Named Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) with a real domain.
