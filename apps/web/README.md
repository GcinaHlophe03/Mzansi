# Mzansi web directory

Browse published businesses, view their contact details, save favorites, and exchange text messages. The same inbox is used by customers and the active owner assigned to the conversation. Results and messages are paginated. Use **Refresh** in a conversation to check for replies.

## Run locally

Run the Django backend using the local setup in the [backend handoff](../../docs/frontend-api.md). For local email tasks without Redis, use Celery eager mode with the memory broker and console email backend as described there.

From this directory with Node 24:

```bash
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Django's development CORS configuration allows that origin. Include an active store belonging to an active, verified vendor in the database to see a real listing. The vendor needs an active owner membership to receive new messages.

## Publish on Cloudflare Pages

1. Deploy a backend revision containing the new `/api/v1/directory/` routes to Render.
2. Use this repository with root directory `apps/web`, build command `npm ci && npm run build`, and output directory `dist`. Set `VITE_API_BASE_URL` to the Render API origin plus `/api/v1`.
3. Add the exact frontend HTTPS origin to Render's `CORS_ALLOWED_ORIGINS` and set `WEB_URL` to that frontend HTTPS origin for account email links. The verification and password-reset links use `/verify-email` and `/reset-password`. Keep the host's single-page-app fallback enabled for these routes.
4. Verify browsing, registration, and a conversation with a staging customer and vendor account. Registration and password reset email delivery require the backend worker and SMTP provider.

Auth uses the backend's JWT endpoints. The web app keeps session tokens in browser tab storage. Favorites and conversations persist in PostgreSQL. Ecommerce endpoints are outside this web release.
