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

## Categories and business registration

The categories migration adds nine starter categories and preserves existing category records. New businesses choose a category when they submit a listing. In Django admin, set **Category** on existing stores that have no category. Older stores can also be found through an active offering in a matching category.

Choose **Business** when creating an account, or open **My business** from any signed-in account. Enter public listing details, location and contact information, and legal vendor details. Choose a logo and cover before saving and check the previews. The website saves the draft first and uploads the selected images. If one upload fails, keep the form open and save again to retry it. A new listing and its separate vendor onboarding application start as drafts. Saving a directory draft is separate from submitting identity documents or applying for payout approval. In Django admin, review the vendor and mark it active and verified, then activate the store when its listing is ready. The owner can edit the draft and upload media before publication.

### Render business images

The logo and cover fields must contain files uploaded to the storage bucket used by the Render service. Files uploaded to a local development bucket are separate. For an existing broken image, replace it under **My business → Edit profile** or upload it from Django admin connected to Render.

The public media storage uses `S3_PUBLIC_BUCKET`, with `S3_ENDPOINT_URL` and the matching storage credentials where required. A web image URL returning 403 usually means direct reads are unavailable. On Render, enable `S3_PUBLIC_SIGNED_URLS=True` if the bucket should remain private and your S3 provider supports presigned GET requests. The app's storage credentials need read and write access to that bucket. If you use a public CDN or a public R2 custom domain, set `S3_PUBLIC_CUSTOM_DOMAIN` to its hostname only. That hostname takes precedence over signed URLs. Neither setting repairs a missing object, which needs to be uploaded again.

The website tries the available business photos and then uses a bundled fallback if an image fails to load.

For local development, logo and cover uploads default to the Django filesystem under `apps/backend/media/public` when `S3_ENDPOINT_URL` is unset. Set `DEV_LOCAL_PUBLIC_MEDIA=True` to explicitly use local storage. Render continues to use its configured object storage.
