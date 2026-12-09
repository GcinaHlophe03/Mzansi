# Web and mobile API handoff

The Django API is mounted at `/api/v1/`. Use `/api/docs/` for Swagger and `/api/schema/` for the live OpenAPI contract. The [backend audit](backend-audit.md) records the verified baseline and release blockers.

## Run against the local backend

From `apps/backend`, create a Python 3.12 virtual environment and install the development requirements. In the configured cloud workspace the environment already exists as `.venv`.

```bash
uv venv --python 3.12 --cache-dir /tmp/mzansi-uv-cache .venv
uv pip install --cache-dir /tmp/mzansi-uv-cache --python .venv/bin/python -r requirements/development.txt
```

Run the first command when creating a new virtual environment. Use an existing local PostgreSQL instance or start the disposable cloud database below. Run the Docker command once per environment. Use `docker start mzansi-postgres` to resume an existing container.

```bash
docker run -d --name mzansi-postgres \
  -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=mzansi \
  -p 127.0.0.1:55432:5432 postgres:16
docker exec mzansi-postgres pg_isready -h 127.0.0.1 -U postgres -d mzansi
```

Repeat the readiness check if PostgreSQL is still initializing. Keep this trust-authenticated database on the isolated local development machine.

```bash
export DATABASE_URL=postgresql://postgres@127.0.0.1:55432/mzansi
export CELERY_TASK_ALWAYS_EAGER=True
export CELERY_BROKER_URL=memory://
export CELERY_RESULT_BACKEND=cache+memory://
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

From a second terminal, `curl -fsS http://127.0.0.1:8000/api/v1/categories/` should return a JSON page. An empty database returns an empty page. Populate published catalog records through development admin or fixtures to exercise the detail screens. Public offerings require an active offering, store, and category and a verified, active vendor, plus an allowed moderation state. [Public offering queryset](../apps/backend/apps/offerings/api/views.py)

- Next.js web can use `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api/v1` when running on the same machine. Development CORS allows the exact origins `http://localhost:3000`, `http://localhost:5173`, and `http://localhost:8081`. Use the listed hostname and port when making browser requests. [Development settings](../apps/backend/config/settings/development.py)
- Expo can use `EXPO_PUBLIC_API_BASE_URL` with a host reachable from its emulator or physical device. The verified cloud server binds to loopback, so a separate device needs a reachable development host and matching Django host settings. Keep the URL configurable independently for web and mobile.
- Generate shared TypeScript contract types from a fresh schema and verify the affected endpoints before relying on generated clients. Preserve trailing slashes. The standard API error envelope is `error.status`, `error.message`, and `error.details`. Some account views return a top-level `detail`; handle both forms. Treat decimal amounts as strings when returned that way by the API.

## First screens

Paths below are relative to `/api/v1/`.

| Screen | API | Contract |
| --- | --- | --- |
| Categories | `GET categories/`, `GET categories/{slug}/` | Public list and slug detail |
| Stores | `GET stores/`, `GET stores/{slug}/` | Public list and slug detail |
| Opening hours | `GET directory/stores/{slug}/hours/`, `GET/PUT directory/my-businesses/{id}/hours/` | Owners replace the weekly schedule in one request. Public access follows store publication. |
| Catalog | `GET offerings/`, `GET offerings/{id}/` | Public list supports `offering_type`, `category`, and `store`. Detail uses the ID. |
| Search | `GET search/` | Public. Uses `q`, `type`, `min_price`, `max_price`, and `ordering`. Returns a bare array capped at 50. |
| Account | `POST auth/register/`, `POST auth/login/`, `GET auth/me/` | Register takes email and password with optional first and last names. Returns `user` and `message`. Login takes email and password and returns `access`, `refresh`, and `user`. |
| Account recovery | `POST auth/verify-email/`, `POST auth/password/change/`, `POST auth/password/reset/`, `POST auth/password/reset/confirm/` | Use the request schemas for each form. Local development delivers email to the Django console. |
| Customer dashboard | `GET orders/`, `GET orders/{id}/`, `GET notifications/` | Authenticated. Notification actions include `POST notifications/{id}/read/` and `POST notifications/read-all/`. |
| Seller dashboard | `GET seller/vendors/`, `seller/stores/`, `seller/offerings/`, `seller/inventory/`, `seller/orders/`, `seller/analytics/vendor/{vendor_id}/` | Authenticated and scoped to accessible vendors. Inventory adjustment and selected media operations have dedicated action routes. |

Paginated DRF lists return `count`, `next`, `previous`, and `results`, with a default page size of 20. Keep search handling separate because its response is an array. [DRF settings](../apps/backend/config/settings/base.py#L252) · [Search view](../apps/backend/apps/search/api/views.py)

Send `Authorization: Bearer <access>` for authenticated requests. POST `{"refresh":"..."}` to `auth/refresh/` and retain the returned token pair. Serialize refresh requests across concurrent failures. POST the refresh token to `auth/logout/` and clear the local session. Access and refresh lifetimes are 15 minutes and 30 days respectively. Use platform secure credential storage on mobile and a server-managed session or equivalent protection for long-lived tokens on web. [Auth serializers](../apps/backend/apps/accounts/api/serializers.py) · [JWT settings](../apps/backend/config/settings/base.py#L327)

Directory store responses include an optional public `whatsapp_number` in international format. Owners set or clear it through the directory business form. Record contact clicks through `POST directory/stores/{slug}/contact-event/` with `channel` set to `whatsapp`, `phone`, `email`, or `website`.

Opening-hours requests have the shape `{"hours":[{"weekday":0,"opens_at":"09:00","closes_at":"17:00","is_closed":false}]}`. Weekdays are numbered from Monday (0) to Sunday (6). Omit unspecified days, use null times for closed days, and interpret earlier closing times as the following day. The directory displays local South African time.

## Directory moderation

Signed-in visitors submit a listing report at `POST directory/stores/{slug}/report/` with a reason code and optional description. The description is required for `OTHER`. Repeating a report while it is open or under review returns the same empty success response. Reports are available only to authorized staff in the web dashboard.

Staff use `GET directory/dashboard/admin/reports/?status=OPEN` and `POST directory/dashboard/admin/reports/{id}/decision/`. The `action` field accepts `INVESTIGATE`, `DISMISS`, `RESOLVE` and `HIDE`. Final decisions require an internal `note` and create an audit action. Hiding requires the store change permission and pauses the listing immediately.

## Flows to keep gated

- **Checkout.** Cart exposes `current/`, `add-product/`, `add-service/`, `add-booking/`, `add-rental/`, `add-digital/`, `add-quote/`, item update/removal, and shipping selection. `POST checkout/start/` expects an idempotency key plus shipping and billing address JSON. Buyer-scoped replay uses the same key and unchanged request fields. Development defaults to the fake provider. When enabled, Payfast returns `payment.checkout_form` with `url`, `method`, and `fields`. Submit the fields unchanged as an HTTPS form POST in a browser and poll `GET checkout/{id}/` after return. On mobile, use a trusted hosted web screen to submit the form in the browser session. Keep live checkout gated pending real provider verification and the Ozow fallback. [API schema](../apps/backend/schema.yml) · [Audit](backend-audit.md#findings-and-completion-criteria)
- **Seller authoring.** Vendor, store, offering, and order routes are read-only apart from explicit action routes such as media management. Seller onboarding has its own application and document endpoints. Build authoring and order management screens once their write contracts are available. [Seller views](../apps/backend/apps/api/v1/seller/views.py) · [Onboarding views](../apps/backend/apps/vendor_onboarding/api/views.py)
- **Files and digital delivery.** The routes include onboarding documents, quote attachments, rental and dispute evidence, seller digital assets, and buyer digital entitlements and downloads. Treat quarantine and finalized assets as distinct states and signed download URLs as short-lived. Verify real storage and worker behavior before exposing the upload and download flows. [API router](../apps/backend/apps/api/v1/urls.py)

See [backend staging and deployment](backend-deployment.md) for runtime settings and provider acceptance checks.
