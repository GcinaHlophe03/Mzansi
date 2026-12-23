# Mzansi Marketplace

Mzansi Marketplace is a multi-vendor commerce platform supporting:

- Physical products
- Services
- Bookings
- Rentals
- Digital products
- Vendor subscriptions
- Marketplace payments
- Vendor payouts
- Delivery integrations
- Messaging
- Reviews
- Promotions
- Marketplace administration

## Applications

### Backend

Django + Django REST Framework + PostgreSQL.

Location:

`apps/backend`

### Web

Next.js + TypeScript.

Location:

`apps/web`

### Mobile

React Native + Expo + TypeScript.

Location:

`apps/mobile`

## Repository Structure

```text
apps/
    backend/
    web/
    mobile/

packages/
infrastructure/
docs/
scripts/
.github/
## Backend documentation

- [Frontend API handoff](docs/frontend-api.md)
- [Backend audit baseline](docs/backend-audit.md)
- [Render and Payfast setup](docs/render-staging.md)
- [Staging and deployment](docs/backend-deployment.md)
