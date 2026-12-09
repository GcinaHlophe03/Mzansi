# Mzansi business launch

The directory accepts free business applications. An owner registers, verifies their email, signs in, creates a business and submits it for review. Staff approve and publish from the web admin dashboard. A published business can add listings and receive messages. Billing is optional and appears in the owner dashboard when a paid plan is configured.

## Publish the directory

1. In Render, deploy the latest `staging` commit and confirm `python manage.py migrate --noinput` runs. The Free plan can run migrations in the existing start command before Gunicorn.
2. In Cloudflare Pages, deploy the same commit. Confirm that `VITE_API_BASE_URL` points to the Render API with the `/api/v1` suffix. Verify `VITE_SUPPORT_EMAIL` and `VITE_CLERK_PUBLISHABLE_KEY`. Confirm that the deployed Django service uses the matching Clerk instance.
3. From a private browser window, register a new test owner at `/dashboard/business/`, confirm the email, sign in and submit a complete business with a logo. Approve it in `/dashboard/admin/`. Open the public profile in a second browser and verify contact links and the listing photo. If a live identity or upload step fails, resolve it before sending prospects to that flow.

## Configure Payfast monthly billing on Render

1. In the staging Django admin, under **Subscriptions → Subscription plans**, add a **Flat Subscription** plan. Choose the plan code, name, description and ZAR monthly price your business intends to charge. Set Active and Public, leave Default off, and configure the features and limits you plan to sell. Copy forward required limits, including the maximum number of stores. Keep the Free default plan active. Existing members continue at the amount authorized when they started.
2. In the staging Render service, set `PAYFAST_ENABLED=True`, `PAYFAST_SANDBOX=True`, `PAYFAST_BUSINESS_BILLING_ENABLED=True`, and `PAYFAST_BUSINESS_PLAN_CODE` to the exact plan code. To offer multiple configured packages, use comma-separated `PAYFAST_BUSINESS_PLAN_CODES` in place of the single code. Keep `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY` and `PAYFAST_PASSPHRASE` on Render. Use values from the same sandbox account. `PUBLIC_API_URL` must be the HTTPS Render origin and `WEB_URL` the HTTPS Cloudflare Pages origin.
3. The owner opens **Business dashboard → Subscription billing** for a published business and confirms the displayed monthly price. Checkout posts to Payfast. Payfast sends business payment notifications to `PUBLIC_API_URL/api/v1/directory/billing/payfast/notify/`. Refresh Billing to see the confirmed state. The browser return alone only indicates navigation.
4. Confirm an initial payment and its token in the provider dashboard. Verify a renewal notification with a distinct payment reference, its replay, and automatic cancellation through the owner dashboard. Confirm that a cancelled member keeps access until the paid period ends. If the sandbox cannot simulate a renewal, verify the provider's actual recurring notification contract with Payfast before taking money.
5. Use a separate production database and Payfast configuration. Keep `PAYFAST_BUSINESS_BILLING_ENABLED=False` until live Payfast recurring card billing is approved and the sandbox acceptance checks pass. Set `PAYFAST_SANDBOX=False` only with the live merchant credentials on the live service. Verify the agreed price and run an authorized real checkout and cancellation before advertising paid memberships.

The directory package migration creates inactive, private Basic (`DIRECTORY_BASIC`, R99 monthly, five catalogue entries) and Growth (`DIRECTORY_GROWTH`, R199 monthly, 30 catalogue entries). It also creates an inactive Premium record with an unlimited catalogue cap. Premium requires you to set the price. Newly configured packages must be made active and public before Payfast can show them. Existing free and custom plans keep their current catalogue limit unless a plan limit is configured.

Growth includes up to three saved promotions per business. Premium has no catalogue or promotion cap and adds premium placement, private product stock counts and eligibility for the Featured page. The Featured page includes published Premium businesses with verified transaction reviews. Staff can set the general directory order for Premium businesses and select, create, or order promotions in the homepage carousel. Scheduled promotions use South African time.

The owner sidebar includes a read-only employee list for existing vendor members and private support chat. Authorized staff read and reply under **Business support**. Approval updates are written to the dashboard and queued for email using the existing notification worker. Confirm that worker and SMTP delivery in your deployment.

## Directory SEO

Deploy Cloudflare Pages with project root `apps/web` to include its `functions` directory. In Cloudflare runtime variables, set `MZANSI_PUBLIC_API_URL` to the public Render API including `/api/v1` and `PUBLIC_WEB_ORIGIN` to the canonical HTTPS web origin. Set Render `WEB_URL` to that same canonical origin so sitemap entries agree with the page canonical links.

Check that `/robots.txt` links to `/sitemap.xml` and that `/sitemap-1.xml` contains public business URLs. View source on a business profile and on a browsable category and city URL (for example `/directory/home-services-plumbing/?city=Durban&province=KwaZulu-Natal`). A populated page should include its heading and business links before JavaScript runs. Empty category/location result pages and arbitrary keyword searches use noindex. Submit the sitemap to Google Search Console after verifying the selected domain.

## Billing support

A checkout reserves one open billing agreement per vendor. Leaving Payfast without completion can leave it pending. Before opening a replacement, reconcile the original reference and any active mandate in Payfast. The read-only **Payfast mandates** list and processed payment webhook records in Django admin provide the references. Keep the checkout disabled if unresolved charges or a provider contract mismatch appear. If renewals stop, plan entitlement checks return to free limits after the paid period ends.

The recurring flow uses Payfast. Ozow automatic renewals require a separate authorized recurring product and integration. Buyer checkout and vendor membership billing have separate payment routes and records.

[Render deployment settings](render-staging.md) · [Payfast integration documentation](https://developers.payfast.co.za/docs) · [Payfast recurring API](https://developers.payfast.co.za/api#recurring-billing)
