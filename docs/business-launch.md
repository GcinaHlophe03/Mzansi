# Mzansi business launch

The directory accepts free business applications. An owner registers, verifies their email, signs in, creates a business and submits it for review. Staff approve and publish from the web admin dashboard. A published business can add listings and receive messages. Billing is optional and appears in the owner dashboard when a paid plan is configured.

## Publish the directory

1. In Render, deploy the latest `staging` commit and confirm `python manage.py migrate --noinput` runs. The Free plan can run migrations in the existing start command before Gunicorn.
2. In Cloudflare Pages, deploy the same commit. Confirm that `VITE_API_BASE_URL` points to the Render API with the `/api/v1` suffix. Verify `VITE_CLERK_PUBLISHABLE_KEY`. Confirm that the deployed Django service uses the matching Clerk instance.
3. From a private browser window, register a new test owner at `/dashboard/business/`, confirm the email, sign in and submit a complete business with a logo. Approve it in `/dashboard/admin/`. Open the public profile in a second browser and verify contact links and the listing photo. If a live identity or upload step fails, resolve it before sending prospects to that flow.

## Configure Payfast monthly billing on Render

1. Deploy the Render backend with migrations. The three built-in directory packages are active in the database. The checkout feature switch controls whether owners see them.
2. In the staging Render service, set `PAYFAST_ENABLED=True`, `PAYFAST_SANDBOX=True`, and `PAYFAST_BUSINESS_BILLING_ENABLED=True`. Keep the sandbox `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY`, and `PAYFAST_PASSPHRASE` together on Render. Set `PUBLIC_API_URL` to the HTTPS Render origin and `WEB_URL` to the HTTPS Cloudflare Pages origin. Leave `PAYFAST_BUSINESS_PLAN_CODE` and `PAYFAST_BUSINESS_PLAN_CODES` blank to show all three built-in packages. If a single-plan override is already set, remove it or replace it with a comma-separated list in `PAYFAST_BUSINESS_PLAN_CODES`.
3. Create a test business. In **Choose a plan**, select a plan, confirm the price and terms, and click **Submit and continue to Payfast**. Enter the test card on Payfast. Payfast posts notifications to `PUBLIC_API_URL/api/v1/directory/billing/payfast/notify/`. After returning, use **Manage billing** to check confirmation. A paid business still requires separate directory approval. Applicants can cancel renewals in Billing while awaiting review. If a paid application is declined, handle any refund through the existing billing support process.
4. Confirm an initial payment and its token in the provider dashboard. Verify a renewal notification with a distinct payment reference, its replay, and automatic cancellation through the owner dashboard. Confirm that a cancelled member keeps access until the paid period ends. If the sandbox cannot simulate a renewal, verify the provider's actual recurring notification contract with Payfast before taking money.
5. Follow [Switch sandbox billing to live](#switch-sandbox-billing-to-live) when the sandbox checks pass.

The directory offers Basic (`DIRECTORY_BASIC`, R99 monthly, five catalogue entries) and Growth (`DIRECTORY_GROWTH`, R199 monthly, 30 catalogue entries). Premium (`DIRECTORY_PREMIUM`) costs R299 monthly and has an unlimited catalogue cap. Existing free and custom plans keep their current catalogue limit unless a plan limit is configured.

Growth includes up to three saved promotions per business. Premium has no catalogue or promotion cap and adds premium placement, private product stock counts and eligibility for the Featured page. The Featured page includes published Premium businesses with verified transaction reviews. Staff can set the general directory order for Premium businesses and prioritize promotions in the homepage carousel. Active owner-created promotions from eligible published businesses appear automatically. Visible, scheduled staff-created promotions also appear automatically. Scheduled promotions use South African time.

The owner sidebar includes a read-only employee list for existing vendor members and private support chat. Authorized staff read and reply under **Business support**. Approval updates are written to the dashboard and queued for email using the existing notification worker. Confirm that worker and SMTP delivery in your deployment.

## Verification documents and address

Applicants can optionally add a public street address and private verification documents. The street address, city and province form the destination in Google Maps. Opening the embedded preview sends the public address to Google. Directory review does not require uploading an identity document.

The upload step uses the vendor verification workflow and sends files to private quarantine. Configure private object storage, the Celery worker, and ClamAV so files can be processed. Staff with verification document permissions can request a short-lived download in the application review after scanning succeeds. Directory approval and commerce identity verification remain separate.

## Directory SEO

Deploy Cloudflare Pages with project root `apps/web` to include its `functions` directory. In Cloudflare runtime variables, set `MZANSI_PUBLIC_API_URL` to the public Render API including `/api/v1` and `PUBLIC_WEB_ORIGIN` to the canonical HTTPS web origin. Set Render `WEB_URL` to that same canonical origin so sitemap entries agree with the page canonical links.

Check that `/robots.txt` links to `/sitemap.xml` and that `/sitemap-1.xml` contains public business URLs. View source on a business profile and on a browsable category and city URL (for example `/directory/home-services-plumbing/?city=Durban&province=KwaZulu-Natal`). A populated page should include its heading and business links before JavaScript runs. Empty category/location result pages and arbitrary keyword searches use noindex. Submit the sitemap to Google Search Console after verifying the selected domain.

## Billing support

A checkout reserves one open billing agreement per vendor. Leaving Payfast without completion can leave it pending. Before opening a replacement, reconcile the original reference and any active mandate in Payfast. The read-only **Payfast mandates** list and processed payment webhook records in Django admin provide the references. Keep the checkout disabled if unresolved charges or a provider contract mismatch appear. If renewals stop, plan entitlement checks return to free limits after the paid period ends.

The recurring flow uses Payfast. Ozow automatic renewals require a separate authorized recurring product and integration. Buyer checkout and vendor membership billing have separate payment routes and records.

[Render deployment settings](render-staging.md) · [Payfast integration documentation](https://developers.payfast.co.za/docs) · [Payfast recurring API](https://developers.payfast.co.za/api#recurring-billing)

## Troubleshoot empty plans or private uploads

Open `/api/v1/directory/business-plans/` on Render. If Payfast configuration is incomplete, `missing_settings` lists the exact Render environment variable names to inspect. It contains no setting values. `AVAILABLE` means the backend lists paid plans. If an owner still sees no plans, check the application's status in their dashboard. An unsubmitted draft cannot open checkout. `BUSINESS_BILLING_DISABLED` means `PAYFAST_BUSINESS_BILLING_ENABLED` is off. `PAYFAST_DISABLED` means `PAYFAST_ENABLED` is off. `PAYFAST_CONFIGURATION_INCOMPLETE` means the merchant ID, merchant key, passphrase, or a required HTTPS origin is missing. `NO_ELIGIBLE_PLANS` means to check the plan-code overrides and that Render applied the plan migrations.

For a failed verification upload, use **Render → your backend web service → Logs** and search for `Private verification document storage unavailable`. `NoSuchBucket` points to a missing or incorrectly named bucket. `AccessDenied` points to access policy or credentials. Endpoint errors point to the storage endpoint or connectivity. Check `S3_QUARANTINE_BUCKET` first, then the shared S3 endpoint, region and credentials. Keep the bucket private. If the upload succeeds but the document never becomes reviewable, check the Celery worker and ClamAV logs separately. Verification documents are optional for directory review. If uploads are unavailable, remove the selected file in the draft to submit the directory application while you resolve storage.


## Subscription finances and support

The staff ledger requires permission to view payment webhook events. It reports confirmed subscription charges by South African calendar month. Use the mode selector to inspect sandbox history. Gross subscription charges are before provider fees, refunds and bank payouts. Reconcile those in Payfast.

The Contact page lists `mzansimarketplace.admin@gmail.com` as the public business inbox. Set up a verified sender separately if the application will send email through an email provider.

## Switch sandbox billing to live

Use the Render service that the public Cloudflare Pages site already calls. Keep a separate sandbox service if you still need to test after switching. Sandbox subscriptions and their cancellation tokens cannot be used in live mode. Use a fresh test business or one without a current sandbox mandate for the live checkout check.

| Where | Setting or action |
| --- | --- |
| Payfast live dashboard | Complete merchant verification, confirm payouts are configured, and confirm recurring card subscriptions are enabled for your account. Copy the live merchant ID and merchant key and use the live integration passphrase. |
| Render → backend service → Environment | Set `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY`, and `PAYFAST_PASSPHRASE` to the matching live values together. Keep these values on Render. |
| Render → backend service → Environment | Set `PAYFAST_ENABLED=True`, `PAYFAST_BUSINESS_BILLING_ENABLED=True`, and `PAYFAST_SANDBOX=False`. |
| Render → backend service → Environment | Set `PUBLIC_API_URL=https://mzansi-vvfu.onrender.com` and `WEB_URL=https://mzansi-1oo.pages.dev` if these are still the public origins. Use origins without `/api/v1`. |
| Render → backend service → Environment | Remove plan-code overrides to offer all three directory plans. Save and deploy. |

1. Open [the Render plans endpoint](https://mzansi-vvfu.onrender.com/api/v1/directory/business-plans/). Expect `availability: AVAILABLE`, `sandbox: false`, and the R99, R199, and R299 plans. The endpoint checks configuration and plan availability. It cannot verify that Payfast accepts your live credentials.
2. Using a separate, authorized buyer account and payment method, complete one real R99 checkout through the owner dashboard. Payfast hosts the card entry. The checkout already sends the notification URL `https://mzansi-vvfu.onrender.com/api/v1/directory/billing/payfast/notify/`.
3. Match the Payfast payment reference to **Admin dashboard → Subscription finances → Live payments** and confirm the plan in **Business dashboard → Billing**. Check that Payfast received the recurring mandate and confirm the expected next billing date. If you cancel the test renewal, verify cancellation in both dashboards. Cancellation stops future renewals and does not refund the initial charge.

[Payfast developer documentation](https://developers.payfast.co.za/docs)

## Publish location pages to Google

1. Deploy the updated backend to Render and the same branch to Cloudflare Pages. Keep `WEB_URL` in Render and `PUBLIC_WEB_ORIGIN` in Cloudflare Pages set to the same public origin. If you attach a custom domain, update both settings and use it in Search Console.
2. In Google Search Console, add a URL-prefix property for the public site. Verify ownership using a method Search Console offers for that property. If you own a custom domain, you can use a Domain property and the provided DNS TXT record.
3. Open **Sitemaps** and submit `sitemap.xml`. The sitemap index includes location-category pages backed by published listings. Open **URL Inspection**, paste the [Durban cafés page](https://mzansi-1oo.pages.dev/directory/food-dining-cafes/?city=Durban&province=KwaZulu-Natal), run **Test live URL**, then request indexing once it has published cafés.
4. Add real Durban cafés with the Cafés category, accurate Durban and KwaZulu-Natal fields, correct street addresses and contact information, and original descriptions and photos. Check the Search Console performance report for queries such as `cafes in durban` and see which pages receive impressions and clicks. Google determines ranking and indexing.

[Google Search Console](https://search.google.com/search-console) · [Google sitemap documentation](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)

## Check private messaging after deployment

Apply Render migrations to add **Test business** to the six named launch listings while retaining their URLs.

Use separate customer and owner accounts to verify that each can send and download one image per chat message. Test a business support thread with an authorized staff account as well. Images are limited to 10 MB on upload and converted to WebP with source metadata removed. The backend serves downloads from the private object bucket after authorizing the thread. Keep public access disabled on that bucket.

Production uses the configured Redis cache for API rate limits. Public browsing remains available anonymously. Check that anonymous callers are denied access to private chats, owner and staff data, and API documentation. Keep proxy settings and ingress rate limits aligned with the actual deployment.

## V1 release checks on the deployed site

- Confirm the same release is live on Render and Cloudflare Pages. Check the directory, a published profile, the sitemap, and desktop and mobile navigation.
- In a private window, register a new personal account and a new business account. Confirm the public site uses the intended Clerk instance and test both welcome emails. Submit and approve one test business and verify the approval email opens the published listing.
- From the personal account, save a listing, post a review, and send a message with a photo. Reply from the business inbox and download the attachment. Verify a third account cannot access that conversation or file.
- Confirm the Payfast plans endpoint shows live mode before accepting paid signups. Use an authorized test buyer to verify one real charge, the finance ledger, and cancellation. An abandoned checkout can leave a pending mandate. Reconcile it in Payfast before resetting billing for that business or accepting a second payment.
- Check deployed HTTPS, enforcement of private routes, and Redis-backed throttling. Rotate any previously shared database password if it is still active.
