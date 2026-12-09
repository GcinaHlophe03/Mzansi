# Mzansi business launch

The directory accepts free business applications. An owner registers, verifies their email, signs in, creates a business and submits it for review. Staff approve and publish from the web admin dashboard. A published business can add listings and receive messages. Billing is optional and appears in the owner dashboard when a paid plan is configured.

## Publish the directory

1. In Render, deploy the latest `staging` commit and confirm `python manage.py migrate --noinput` runs. The Free plan can run migrations in the existing start command before Gunicorn.
2. In Cloudflare Pages, deploy the same commit. Confirm that `VITE_API_BASE_URL` points to the Render API with the `/api/v1` suffix. Verify `VITE_SUPPORT_EMAIL` and `VITE_CLERK_PUBLISHABLE_KEY`. Confirm that the deployed Django service uses the matching Clerk instance.
3. From a private browser window, register a new test owner at `/dashboard/business/`, confirm the email, sign in and submit a complete business with a logo. Approve it in `/dashboard/admin/`. Open the public profile in a second browser and verify contact links and the listing photo. If a live identity or upload step fails, resolve it before sending prospects to that flow.

## Configure Payfast monthly billing on Render

1. In the staging Django admin, under **Subscriptions → Subscription plans**, add a **Flat Subscription** plan. Choose the plan code, name, description and ZAR monthly price your business intends to charge. Set Active and Public, leave Default off, and configure the features and limits you plan to sell. Copy forward required limits, including the maximum number of stores. Keep the Free default plan active. Existing members continue at the amount authorized when they started.
2. In the staging Render service, set `PAYFAST_ENABLED=True`, `PAYFAST_SANDBOX=True`, `PAYFAST_BUSINESS_BILLING_ENABLED=True`, and `PAYFAST_BUSINESS_PLAN_CODE` to the exact plan code. The last two settings are new. Keep `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY` and `PAYFAST_PASSPHRASE` on Render. Use values from the same sandbox account. `PUBLIC_API_URL` must be the HTTPS Render origin and `WEB_URL` the HTTPS Cloudflare Pages origin.
3. The owner opens **Business dashboard → Billing** for a published business and confirms the displayed monthly price. Checkout posts to Payfast. Payfast sends business payment notifications to `PUBLIC_API_URL/api/v1/directory/billing/payfast/notify/`. Refresh Billing to see the confirmed state. The browser return alone only indicates navigation.
4. Confirm an initial payment and its token in the provider dashboard. Verify a renewal notification with a distinct payment reference, its replay, and automatic cancellation through the owner dashboard. Confirm that a cancelled member keeps access until the paid period ends. If the sandbox cannot simulate a renewal, verify the provider's actual recurring notification contract with Payfast before taking money.
5. Use a separate production database and Payfast configuration. Keep `PAYFAST_BUSINESS_BILLING_ENABLED=False` until live Payfast recurring card billing is approved and the sandbox acceptance checks pass. Set `PAYFAST_SANDBOX=False` only with the live merchant credentials on the live service. Verify the agreed price and run an authorized real checkout and cancellation before advertising paid memberships.

## Billing support

A checkout reserves one open billing agreement per vendor. Leaving Payfast without completion can leave it pending. Before opening a replacement, reconcile the original reference and any active mandate in Payfast. The read-only **Payfast mandates** list and processed payment webhook records in Django admin provide the references. Keep the checkout disabled if unresolved charges or a provider contract mismatch appear. If renewals stop, plan entitlement checks return to free limits after the paid period ends.

The recurring flow uses Payfast. Ozow automatic renewals require a separate authorized recurring product and integration. Buyer checkout and vendor membership billing have separate payment routes and records.

[Render deployment settings](render-staging.md) · [Payfast integration documentation](https://developers.payfast.co.za/docs) · [Payfast recurring API](https://developers.payfast.co.za/api#recurring-billing)
