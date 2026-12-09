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

New directory logos and covers are converted to web-sized WebP images and stored in PostgreSQL by default. They use signed URLs served by Django. Deploy the stores migration before testing new uploads. You can replace a missing or broken photo under **My business → Edit profile** or from Django admin.

Existing photos saved to object storage still use the original storage backend. Those files need to exist in the bucket associated with Render. If an old object URL returns 403, re-upload the image or restore access to the original bucket. To store new logos and covers on a configured object storage provider, set `DIRECTORY_DATABASE_PHOTOS=False`. That does not migrate previously stored photos. The public storage options are `S3_PUBLIC_BUCKET`, the provider's `S3_ENDPOINT_URL` and credentials, and either `S3_PUBLIC_SIGNED_URLS=True` or `S3_PUBLIC_CUSTOM_DOMAIN` for a public hostname.

The website tries the available business photos and then uses a bundled fallback if an image fails to load.

If testing the object-storage mode locally, set `DIRECTORY_DATABASE_PHOTOS=False`. With no local S3 endpoint configured, development serves public files under `apps/backend/media/public`. Private verification documents and other media are separate from database-backed directory photos.

## Clerk authentication

The site uses its own email/password and verification-code forms on top of Clerk. Without a Clerk publishable key, the existing Django sign-in remains available. Configure **email address, password, and email verification code** in the Clerk dashboard. Keep the Clerk production allowed domains and frontend URL aligned with your published website.

1. In **Render → backend service → Environment**, add `CLERK_ISSUER` (the HTTPS Clerk Frontend API issuer shown in the Clerk dashboard), `CLERK_SECRET_KEY` (the server-side Clerk key), and `CLERK_ALLOWED_ORIGINS` (comma-separated exact frontend origins, with no trailing slash). Add those same frontend origins to `CORS_ALLOWED_ORIGINS`.
2. Deploy the Render backend and run migrations. Then in **Cloudflare Pages → Settings → Variables and Secrets**, set `VITE_CLERK_PUBLISHABLE_KEY` to the publishable key for that same Clerk instance, and rebuild. Keep the secret key in Render.
3. Test signup, email-code confirmation, sign-in, and password reset in the selected Clerk instance. An existing Mzansi account asks for its old Mzansi password once to link its data. Use a personal or business account for this flow. Django admin staff accounts continue through Django admin.

## Directory release

- Business profile links follow `/province/city/category/subcategory/business/` when all fields are available. Profiles without a subcategory use a shorter link. Existing hash-based profile links still work. Keep the static host's single-page fallback enabled.
- Owners can add product and service listings, choose fixed pricing, starting prices or quotes, upload a photo, and hide listings. These are directory entries with ZAR prices and no purchase action.
- The **Submit for review** action puts a complete profile in Django admin's store queue. Staff open the application in the web admin dashboard and can approve and publish it, request changes, or reject it. Owners see review notes and can resubmit when changes were requested. Private verification documents and payout setup remain separate.
- Privacy, terms, listing rules, and contact pages are in the footer. Set `VITE_SUPPORT_EMAIL` in Pages and review the legal copy against your operator identity, records retention, and POPIA processes before public launch.

### Adding items through Django admin

Use **Stores → Directory listings** for products and services that should appear on the public business profile. The separate **Offerings → Offerings** area manages marketplace catalog records. Staff can save photos in either area using the default database-backed photo storage. Offering videos and PDFs still need working object storage. Photos that exceed the supported dimensions are rejected in the admin form.

## Dashboards

- **Business owners** open `/dashboard/business/` with their business account. The dashboard shows counts for live stores, drafts, submissions, and catalog listings. Owners can manage their own profiles, photos, listings, and inbox.
- **Staff** open `/dashboard/admin/` with their existing Django staff credentials. The dashboard checks staff status and store permissions on the server. Use Business Applications to see the submitted profile, photos, business details and review history, then approve, request changes or reject. Directory approval publishes the listing but does not change vendor verification or unlock marketplace payments. Staff need store change and vendor view permissions for a decision. Restricted, suspended or rejected vendors cannot receive directory approval. Use a separate business account for the public Clerk flow.

The web app uses Clerk Core 3 via `@clerk/react`. For an existing deployment, leave the same Clerk keys and URLs in place, deploy the backend first, and rebuild the Cloudflare Pages site with the new lockfile. Verify custom sign-in and email confirmation against that Clerk instance.


### Directory analytics

Both dashboards offer daily charts with 7-, 30- and 90-day windows. Owner totals are scoped to their businesses. Profile views count profile requests, contact clicks count phone, email and website actions, and favorites count new saves. Conversations and messages use existing messaging records. Staff also see new account and store submission counts. Profile, contact and favorite events are measured from this release onward. These counts are activity, not unique visits, completed enquiries or sales.
