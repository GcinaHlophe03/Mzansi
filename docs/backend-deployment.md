# Backend staging and deployment

Run the acceptance checks below from `apps/backend`. The deployment target needs PostgreSQL, a private Redis instance, S3-compatible object storage, ClamAV, SMTP, and an HTTPS reverse proxy. Use separate staging credentials, buckets, and databases. Keep secrets in the deployed service's environment or secret manager.

## Production settings

| Configuration | Required values |
| --- | --- |
| Django | `DJANGO_SETTINGS_MODULE=config.settings.production`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, and `CSRF_TRUSTED_ORIGINS` when using cross-origin Django form submissions |
| Database and Redis | `DATABASE_URL`, `REDIS_CACHE_URL`, `CELERY_BROKER_URL`, and `CELERY_RESULT_BACKEND`. Use separate Redis logical databases or instances. Keep eager tasks disabled. |
| Storage | Distinct `S3_PUBLIC_BUCKET`, `S3_PRIVATE_BUCKET`, and `S3_QUARANTINE_BUCKET`. Use a workload identity where available, or supply `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` securely. Configure `S3_ENDPOINT_URL` for an S3-compatible service and set `S3_REGION_NAME` as needed. |
| Scanner | `MALWARE_SCAN_HOST`, `MALWARE_SCAN_PORT`, and optional `MALWARE_SCAN_TIMEOUT`. Limit access to the scanner to the application network. |
| Email | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`. Set `WEB_URL` to the deployed HTTPS frontend. |
| Proxy | Have the trusted ingress overwrite the forwarded protocol header. Set `DJANGO_TRUSTED_PROXY_COUNT` to the number of known proxies only when the ingress also sanitizes `X-Forwarded-For`. Configure ingress limits as well as application throttles. |
| Payfast staging | Set `PUBLIC_API_URL` to the HTTPS API origin, set `WEB_URL`, and supply `PAYFAST_MERCHANT_ID`, `PAYFAST_MERCHANT_KEY`, and `PAYFAST_PASSPHRASE` through the staging secret manager. Set `PAYFAST_ENABLED=True` and leave `PAYFAST_SANDBOX=True` for sandbox testing. |

Public media requires read access through the configured public bucket policy. Private objects require authorization and short-lived signed links. Keep the quarantine bucket private and deny direct end-user access; workers need access to read and promote clean files. Configure lifecycle and backup policies in the storage service.

## Release steps

1. Install `requirements/production.txt` in the deployment image. Run `python manage.py check --deploy --fail-level WARNING`, `python manage.py migrate --noinput`, and `python manage.py collectstatic --noinput`. Serve collected admin static files through the deployment platform or reverse proxy.
2. Run the web process with `gunicorn config.wsgi:application`. Run `celery -A config worker --loglevel=INFO` and a single `celery -A config beat --loglevel=INFO --schedule=/tmp/mzansi-celerybeat` as dedicated processes with the same settings. Keep the beat schedule outside the tracked checkout.
3. Verify database connectivity, worker task delivery, scheduled jobs, and a real HTTPS API request. Test verification and reset email, upload quarantine and promotion, scanner failure, and signed private downloads with dedicated staging fixtures.
4. Verify a Payfast sandbox payment from an authenticated checkout through the callback at `/api/v1/payments/payfast/notify/`. Check that order, payment, cart, inventory, and ledger each transition once. Repeat with a duplicate callback and a cancelled return. Verify that a late settlement creates an unresolved event and is escalated for reconciliation. Reconcile refunds and payouts with the provider before going live.
5. Verify Ozow against its merchant documentation and credentials before adding it to checkout. Select the fallback before issuing a payment attempt. After a request might have reached a provider, confirm that the original attempt cannot settle before offering another provider.

## Current payment status

Payfast hosted checkout and its server-validated ITN path are behind `PAYFAST_ENABLED`, which defaults to false. Local tests mock Payfast's validation endpoint. The real sandbox, refunds, late-settlement operations, and Ozow are outstanding. An unresolved payment webhook event logs the payment identifier for operations and remains available for reconciliation. Never fulfill from a frontend redirect or reported client payment status.

The current Cloud network policy blocks the provider documentation and sandbox hosts. The environment draft proposes the required documentation and payment domains. Review and save the draft in environment settings to apply the access changes where supported.
