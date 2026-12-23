# Mzansi backend audit

Audited on 3 December 2026 at commit `1fa063fdb72f697a67e25f0fc45438cd9d8a4aa4`. The workspace started clean and matched GitHub `main`. The local reflog contained only the checkout entry, and Git reported no unreachable objects. This checkout provides no evidence of additional recoverable work. The web and mobile directories contain only placeholders.

This page records the original audit baseline. See [backend staging and deployment](backend-deployment.md) for the implementation and verification steps added afterward.

The local PostgreSQL-backed API is suitable for starting browse, search, account, and read-only dashboard screens. Production deployment, live checkout, and several seller/customer workflows still have backend work outstanding. See the [frontend API handoff](frontend-api.md) for routes and local setup.

## Verified in the cloud environment

| Check | Result |
| --- | --- |
| Django development system checks | Passed |
| PostgreSQL migrations | Applied and current |
| Migration drift | `makemigrations --check --dry-run` reported no changes |
| Django tests on PostgreSQL | 50 passed using the local settings module |
| Live API | `GET /api/v1/categories/` returned HTTP 200 and the expected empty paginated response |
| Fresh OpenAPI generation and validation | Zero errors, six warnings (five unique). The tracked schema differs from the fresh output in two serializer defaults. |
| Production system check | Failed during model import because the `public` storage alias is missing |
| Repository testing settings | Fail at the same storage lookup. The local settings module reuses the development aliases and permits Django's test client host. |

The suite includes account, vendor, store, offering, inventory, physical checkout, messaging, notification, review, onboarding, and upload tests. Live S3-compatible storage, ClamAV, Redis workers and beat, external email, and a real payment provider were outside the verified setup.

## Findings and completion criteria

| Priority | Finding | Completion criteria |
| --- | --- | --- |
| P0 | Checkout's start service finds an existing session by idempotency key alone and returns it before verifying ownership. The start view serializes that returned session directly. This is an object-authorization defect, distinct from the customer-scoped checkout detail route. | Scope replay to the authenticated owner and bind it to the intended checkout request. Cover ownership, same-request retries, changed payloads, and concurrent retries with regression tests. [Service](../apps/backend/apps/checkout/services/checkout_service.py#L57) · [View](../apps/backend/apps/checkout/api/views.py#L87) |
| P0 | Production and test settings inherit base settings without the storage aliases used by models. Production fails at startup with otherwise sufficient settings to reach model import. | Provide explicit environment-specific storage aliases. Use isolated storage for tests and configured buckets for production. Run production startup and deployment checks and the test suite directly from the repository. [Production](../apps/backend/config/settings/production.py) · [Testing](../apps/backend/config/settings/testing.py) · [Development storage](../apps/backend/config/settings/development.py#L29) |
| P0 for paid launch | Checkout accepts only `FAKE`, whose URL points to a development frontend route. Payment finalization exists as a service and is called directly in the physical checkout test. No provider callback route is mounted. | Integrate the selected gateway and verified webhook processing. Prove payment, duplicate callback handling, fulfillment, cancellation/refunds, and the required reconciliation and payout workflows in a sandbox. [Checkout serializer](../apps/backend/apps/checkout/api/serializers.py) · [Fake gateway](../apps/backend/apps/payments/providers/fake.py) · [Payment service](../apps/backend/apps/payments/services/payment_service.py) |
| P1 | Seller vendor, store, offering, and order resources use read-only viewsets with selected action routes. The API also mounts quote attachments, rental evidence, and dispute evidence without corresponding general lifecycle APIs. Messaging, reviews, saved items, and subscriptions have backend code but lack mounted public API resources. | Define the first-release flows and add the appropriate creation, update, state-transition, and access-control contracts for each selected flow. Provision seller and catalog data through Django admin or verified fixtures in the interim. [API router](../apps/backend/apps/api/v1/urls.py) · [Seller views](../apps/backend/apps/api/v1/seller/views.py) |
| P1 | File flows depend on object storage and quarantine processing. Local eager mode does not exercise broker delivery, scheduled recovery, or real scanning. | Run an integration environment with the required buckets, Redis, worker, beat, and ClamAV. Verify promotion, rejected files, scanner failure, retry, private downloads, expiry, and tenant isolation. [Upload tasks](../apps/backend/apps/uploads/tasks.py) · [Scanner settings](../apps/backend/config/settings/base.py#L473) |
| P1 | Account routes expose login, registration, and reset, with no DRF throttling configured in source. External email delivery remains unverified. | Define and test deployment rate limits for sensitive account flows and verify that verification and password reset links reach real clients in staging. [Account routes](../apps/backend/apps/accounts/api/urls.py) · [DRF settings](../apps/backend/config/settings/base.py#L252) |
| P1 | OpenAPI validates structurally but has unresolved parameter, queryset/introspection, and enum warnings. There is no checked-in CI workflow enforcing migrations, tests, or schema regeneration. | Resolve the annotations, publish a reproducible schema, and make backend checks and TypeScript contract generation part of CI. [Tracked schema](../apps/backend/schema.yml) · [Schema routes](../apps/backend/config/urls.py) |

## Suggested delivery order

1. Fix checkout ownership and production/test boot. Keep checkout gated and use synthetic data while it is under development.
2. Start web and mobile with browse, search, and account screens. Add a deterministic, published catalog fixture so both clients can exercise list and detail views.
3. Decide which offering types and seller operations belong in the first release. Complete their missing APIs and integration tests, then enable the corresponding screens.
4. Verify payments, fulfillment, uploads, and operations in staging before enabling those flows for real users.
