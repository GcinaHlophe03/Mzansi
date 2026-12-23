# Deploy Mzansi to Render and test Payfast

Use the GitHub `staging` branch for this service. Everything below happens in your browser unless a step names the Render Shell. Use separate resources and Payfast sandbox credentials for staging.

## 1. Create the Render services

1. In Render, select **New → Postgres**. Name it `mzansi-staging-db`. After creation, copy its **Internal Database URL** from the database's connection details.
2. Select **New → Key Value**. Name it `mzansi-staging-redis` and create it in the same region. Copy its **Internal URL**. Use a persistent instance with no key eviction for the Celery broker.
3. Open the web service you already created, or select **New → Web Service**. Connect GitHub and choose `GcinaHlophe03/Mzansi`. Use the same region as Postgres and Key Value. Use an always-on instance for callback testing.
4. In the web service's **Settings**, enter these values. Wait to deploy until the environment variables in step 2 are saved.

| Render field | Value |
| --- | --- |
| Branch | `staging` |
| Root Directory | `apps/backend` |
| Runtime | Python |
| Build Command | `pip install -r requirements/production.txt && python manage.py collectstatic --noinput` |
| Pre-Deploy Command | `python manage.py migrate --noinput` |
| Start Command | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT` |
| Health Check Path | `/api/v1/categories/` |

The pre-deploy command requires a Render plan that supports it. For a dedicated single-instance staging service without that feature, use `python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT` as the start command. Run database migrations once per release before starting web and worker processes in a multi-instance deployment.

## 2. Set Render environment variables

Open your web service, then **Environment → Add Environment Variable**. Enter each name and value on a separate row. Replace the example hostnames and bucket names with your own values. Put credentials only in Render's Environment page.

| Name | Value and where to get it |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.production` |
| `DJANGO_SECRET_KEY` | Generate a fresh random value in Render using **Generate** or use a password manager to generate a random string of at least 50 characters. |
| `JWT_ACCESS_SECRET`, `JWT_REFRESH_SECRET` | Generate a different random secret for each key. |
| `DATABASE_URL` | The Postgres **Internal Database URL** from step 1. |
| `REDIS_CACHE_URL` | The Key Value **Internal URL**, using Redis logical database 2 where supported. For example, if the URL ends in `/0`, replace that suffix with `/2`. |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | The Key Value Internal URL with logical database 0 for the broker and 1 for results where supported. Use separate instances if your Redis deployment supports only database 0. |
| `CELERY_TASK_ALWAYS_EAGER` | `False` |
| `DJANGO_ALLOWED_HOSTS` | The Render API hostname, for example `mzansi-staging.onrender.com`. Enter the hostname without `https://` or a path. |
| `PUBLIC_API_URL` | Your API origin, for example `https://mzansi-staging.onrender.com`. |
| `WEB_URL` | The HTTPS frontend origin. For an API-only sandbox smoke test, you can temporarily use the API origin. The browser return page will be unavailable until the frontend implements `/checkout/{id}`. The Payfast callback can still settle the order. |
| `CORS_ALLOWED_ORIGINS` | The frontend's HTTPS origin, as a comma-separated list if needed. For the API-only smoke test, using the API origin is sufficient. |
| `CSRF_TRUSTED_ORIGINS` | Add the HTTPS origin of any separately hosted approved admin or Django form client. Leave unset for same-origin admin. |
| `S3_PUBLIC_BUCKET`, `S3_PRIVATE_BUCKET`, `S3_QUARANTINE_BUCKET` | Three distinct bucket names from your storage dashboard. Public media needs a public delivery policy. Private and quarantine buckets need private access policies. |
| `S3_REGION_NAME`, `S3_ENDPOINT_URL`, `S3_ADDRESSING_STYLE` | Region from your storage provider, HTTPS endpoint for S3-compatible providers, and `path` or `virtual` as the provider documents. Leave `S3_ENDPOINT_URL` unset for AWS S3. |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | App-scoped credentials from your storage provider. If you have workload identity with a supported credential chain, use it instead. |
| `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY`, `PAYFAST_PASSPHRASE` | Use the sandbox merchant ID and key displayed in your Payfast sandbox account, and the matching passphrase configured in the sandbox integration settings. Keep the three values you already entered if they belong to that account. |
| `PAYFAST_ENABLED`, `PAYFAST_SANDBOX` | `True` for both when you are ready to test. Until then use `PAYFAST_ENABLED=False`. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | Values from your SMTP provider. Port 587 and `True` are typical for STARTTLS. Use a verified sender address. |
| `MALWARE_SCAN_HOST`, `MALWARE_SCAN_PORT` | The private hostname and port of your ClamAV daemon. The usual port is `3310`. |

For an API and checkout smoke test, set the required bucket names and Redis URL before building. Actual email and uploads require working SMTP, object storage, and ClamAV. For full staging, run a Render **Background Worker** with `celery -A config worker --loglevel=INFO` and a separate single-instance scheduler with `celery -A config beat --loglevel=INFO --schedule=/tmp/mzansi-celerybeat`. Use the same branch, root directory, dependency installation, and runtime settings. Keep ClamAV on a private network.

## 3. Deploy and check the server

1. Save your environment variables, then choose **Manual Deploy → Deploy latest commit** in the Render web service.
2. Watch **Logs** for the build, migrations, and Gunicorn startup. Open `https://YOUR-RENDER-HOST/api/v1/categories/`. Success is HTTP 200 with JSON containing `count` and `results`.
3. Open `https://YOUR-RENDER-HOST/admin/`. Create an admin from the **Render Shell** using `python manage.py createsuperuser` if your service exposes a shell. Use Django admin or staging fixtures to prepare a test customer, sellable product, stock, and shipping option.

## 4. Test Payfast Sandbox

For business memberships and recurring charges, use the [business launch guide](business-launch.md). The flow below tests buyer orders.

1. In Payfast Sandbox, confirm the merchant details and configured passphrase match the three variables in Render. Make sure Render has `PAYFAST_SANDBOX=True`, `PAYFAST_ENABLED=True`, and the correct HTTPS `PUBLIC_API_URL`.
2. The API supplies the Payfast notification URL in each checkout form. The URL should be `https://YOUR-RENDER-HOST/api/v1/payments/payfast/notify/`. If Payfast's sandbox dashboard asks for a notification URL, enter that exact address. The frontend return URL is a separate field.
3. Sign in as the staging customer, add a product to the cart, and start checkout. The API response contains `payment.checkout_form`. Submit those fields unchanged as an HTML form POST to the URL in the response. Its host should be `sandbox.payfast.co.za`.
4. Complete the purchase using the Payfast sandbox payment flow. Check the staging API or admin for a completed checkout and paid order. Confirm one processed webhook event, one settlement, and one inventory deduction. A browser return alone does not prove a successful payment.
5. Before accepting real payments, verify duplicate callbacks, declines, expired reservations, reconciliation and refunds, email and file flows, monitoring, and backups in staging. Ozow fallback is outstanding. Keep the live service disabled for incoming payments until those release checks pass.

[Backend deployment runbook](backend-deployment.md) · [Frontend API handoff](frontend-api.md) · [Render Django guide](https://render.com/docs/deploy-django) · [Payfast documentation](https://developers.payfast.co.za/docs)


## Directory email notifications

Clerk sends verification emails for Clerk accounts. Mzansi queues email for directory application submissions and decisions, new customer and business messages, and staff support replies. Message alerts use verified email addresses and at most one alert per recipient and conversation in ten minutes. The email contains a link to sign in and read the message.

On Render Free, use an HTTPS email provider because outbound SMTP ports are blocked. This project supports Resend over HTTPS. Verify a sender domain in Resend, create a sending API key, and in Render **Environment** set `RESEND_API_KEY` and `DEFAULT_FROM_EMAIL` (for example `Mzansi <notifications@YOUR-VERIFIED-DOMAIN>`). Keep the API key on Render. On a Render plan that permits SMTP, you can use the SMTP variables above instead.

Run the Celery worker with the same email settings as the web service and keep the periodic recovery task running with Celery Beat. For a low-volume single-service trial without a worker, set `CELERY_TASK_ALWAYS_EAGER=True` on the web service. Delivery then runs after the request’s database transaction commits, so email provider delays can slow responses. A worker and Beat provide background delivery and pending-email recovery; use those for production. Verify by sending a message between two staging accounts with verified email addresses and checking the recipient inbox.

### Send Mzansi mail from the Gmail business inbox

The Gmail API works over HTTPS. Mzansi sends the personal or business welcome after email verification and sends a separate email with the public listing link on approval. Clerk continues to send its own email verification code.

1. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project and enable **Gmail API**. In **Google Auth Platform**, configure an external consent screen and create a **Web application** OAuth client. Add `https://developers.google.com/oauthplayground` as an authorized redirect URI. When testing, add `mzansimarketplace.admin@gmail.com` under test users. External OAuth apps in Testing can issue refresh tokens that expire after seven days. Use a published configuration that meets Google's requirements for ongoing delivery.
2. Open [OAuth Playground](https://developers.google.com/oauthplayground/), open its settings and choose **Use your own OAuth credentials**. Use the client ID and secret you created. Authorize only the `https://www.googleapis.com/auth/gmail.send` scope while signed into the Mzansi Gmail account. Exchange the authorization code for tokens and keep the refresh token private.
3. In **Render → Environment**, set `GMAIL_API_ENABLED=True`, `GMAIL_OAUTH_CLIENT_ID`, `GMAIL_OAUTH_CLIENT_SECRET` and `GMAIL_OAUTH_REFRESH_TOKEN`. Repeat on the mail worker if you run one. Mzansi sets the From address automatically in Gmail mode. Deploy the latest backend with migrations. Keep the credentials in Render.
4. Register and verify a personal account and a business account using addresses you control. Submit and approve a test listing. Confirm the two welcome messages and the approval email arrive from `mzansimarketplace.admin@gmail.com` and that the approval email opens the public listing.

## Paystack test checkout

Use a dedicated test environment. Set PAYSTACK_SECRET_KEY to a Paystack test secret on the backend.
The existing PAYFAST_SANDBOX flag must be True for test billing. Changing that flag on a live
system affects existing subscription visibility. Keep live and test databases separate.
In Paystack test settings use the backend URL ending in /api/v1/payments/paystack/webhook/.
WEB_URL should point to the owner dashboard origin. Deploy the frontend and backend together.

After migrations, look for "Paystack test key accepted" and the monthly prices in Render logs.
The probe reads the plans API without creating a payment. The business-plans endpoint reports
the selected provider and mode. Each enrollment creates a dedicated monthly plan so renewals
can be matched to a business. Existing Payfast subscriptions retain their original provider.
Leave Payfast credentials in place until all those subscriptions have ended.

## Manual EFT for business memberships

Set EFT_BANK_NAME, EFT_ACCOUNT_HOLDER, EFT_ACCOUNT_TYPE, EFT_ACCOUNT_NUMBER (6–16 digits)
and EFT_BRANCH_CODE (6 digits) together on the backend. Verify the values independently
before enabling them. They become visible to authenticated owners with pending transfers.
No payer credentials, card numbers, OTPs or uploads are needed. Real EFT is independent of
card mode. Configuring EFT hides new sandbox card enrollments. Live hosted checkout remains
an alternative when configured. Existing card commitments must be reconciled before changing methods.

In the business dashboard select Billing, a plan and bank transfer. Transfer exactly once.
The reference is specific to the request. If details change, staff must reconcile outstanding
requests against the original receiving account. Removing any required variable pauses new
transfers and confirmations.

Staff need subscriptions.review_eft or superuser access. In /dashboard/admin/#eft open
the request, verify cleared funds directly in the receiving account, and enter the exact
reference, amount and unique bank transaction ID. Do not enter a card or account number.
Approve only once. Decline only after confirming no funds arrived and telling the owner
to stop payment. Approval starts one calendar month and appears under live subscription
finances. Renewal after expiry requires a fresh reference. Application approval is separate.
