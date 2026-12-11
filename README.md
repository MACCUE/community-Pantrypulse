# PantryPulse

PantryPulse is a full-stack food-surplus sharing platform aligned with **UN SDG 2: Zero Hunger**. It connects donors with recipients, handles quantity-aware reservations and pickup verification, and automatically reports the environmental and meal impact of completed pickups.

> A separate Django reservations app is also included in [`django_app/`](./django_app/). It runs locally with SQLite, reuses the original images in `client/public/`, and includes recipient login plus staff-only management. See [`django_app/README.md`](./django_app/README.md) for local and Render setup.

## Features

- Donor and recipient profile setup in the web UI, with server-generated IDs and role validation
- Searchable surplus-food listings with expiry and pickup-window rules
- Quantity reservations with generated pickup codes
- Atomic stock decrementing to prevent over-reservation
- Pickup completion with automatic impact-log creation
- Live dashboard totals for kilograms saved, meals equivalent, and completed pickups
- Responsive React UI for publishing, reserving, and completing pickups
- Health endpoint, CORS configuration, validation, and NestJS Observe instrumentation

Profiles are not password-protected or email-verified, and are saved in the current browser. Do not treat them as authenticated accounts.

## Advanced feature

**Live waste-impact dashboard:** completing a reservation creates an impact record. PantryPulse calculates an estimated 0.5 kg saved and 2 meals per claimed quantity unit, then aggregates the completed-pickup totals for the dashboard.

## Tech stack

| Area | Technology |
|---|---|
| API | NestJS 12, TypeScript |
| Database | PostgreSQL, Prisma 7 |
| Web | React 19, Vite |
| Validation | class-validator, class-transformer |
| Testing | Vitest, Supertest |
| Observability | NestJS Observe |

## Architecture

```text
React client -> NestJS REST API -> Prisma -> PostgreSQL
                                      |
                                      +-> ImpactLog records
```

The API is split into `users`, `listings`, `reservations`, `impact-logs`, and `prisma` modules. Reservation stock changes and impact creation use Prisma transactions or guarded updates so concurrent reservations cannot oversell stock.

## Repository layout

```text
pantrypulse-api/
├── src/                 NestJS application modules
├── prisma/schema.prisma Database schema
├── test/                Supertest e2e tests
├── client/              React + Vite frontend
├── README.md
├── DEPLOYMENT.md
└── CONTRIBUTIONS.md
```

## Local setup

### Prerequisites

- Node.js 20 or newer
- PostgreSQL 14 or newer

### API

From the repository root:

```bash
npm install
Copy-Item .env.example .env  # PowerShell; use cp .env.example .env on macOS/Linux
npx prisma generate
npx prisma migrate deploy
npm run start:dev
```

Required environment variables:

```text
DATABASE_URL=postgresql://user:password@localhost:5432/pantrypulse
CORS_ORIGINS=http://localhost:5173
PORT=3000
```

Optional observability variables:

```text
OBSERVE_APP_KEY=<key>
OBSERVE_APP_SECRET=<secret>
```

### Frontend

```bash
cd client
npm install
Copy-Item .env.example .env  # PowerShell; use cp .env.example .env on macOS/Linux
npm run dev
```

Set `VITE_API_URL=http://localhost:3000` in `client/.env`.

## Tests and build

```bash
cd pantrypulse-api
npm test
npm run test:e2e
npm run build
cd client
npm run build
```

The unit suite covers listing validation, reservation stock races, pickup completion, impact logging, and profile creation. The e2e suite registers donor and recipient profiles, uses their generated IDs to publish and reserve a listing, completes pickup and verifies impact, and checks health and input validation.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API status message |
| GET | `/health` | Health check |
| GET | `/users` | List users |
| POST | `/users` | Register a donor or recipient profile and receive its generated ID |
| GET | `/listings` | Browse listings |
| POST | `/listings` | Publish surplus food |
| GET | `/reservations` | List reservations |
| POST | `/reservations` | Reserve a quantity |
| PATCH | `/reservations/:id/complete` | Complete a pickup |
| GET | `/impact-logs/summary` | SDG impact totals |

Example donor profile registration:

```json
{
  "name": "Community Donor",
  "email": "donor@example.invalid",
  "role": "DONOR",
  "location": "Community pantry"
}
```

The frontend creates and stores the generated profile ID for listing and reservation requests, so users do not need to guess or enter an ID.

Example reservation:

```json
{
  "listingId": "<listing-id>",
  "recipientId": "<recipient-user-id>",
  "quantity": 2
}
```

Example pickup completion:

```json
{
  "pickupCode": "ABC123"
}
```

## SDG alignment

PantryPulse supports **UN Sustainable Development Goal 2: Zero Hunger** by reducing edible-food waste, connecting surplus food to recipients, and making saved food and estimated meal quantities visible to the community.

## Deployment

The live PantryPulse app is available at [pantrypulse-web.onrender.com](https://pantrypulse-web.onrender.com). The API is hosted at [pantrypulse-api-29co.onrender.com](https://pantrypulse-api-29co.onrender.com), with its [health endpoint](https://pantrypulse-api-29co.onrender.com/health).

See [DEPLOYMENT.md](DEPLOYMENT.md) for verified production endpoints and provider-neutral deployment instructions. The free hosting plan may sleep when inactive, so the first request can take longer while the services wake.

## Screenshots

![PantryPulse dashboard](docs/screenshots/pantrypulse-dashboard.png)

![Live PantryPulse donor profile registration form](docs/screenshots/pantrypulse-profile-registration.png)

The second screenshot was captured from the deployed Render frontend and shows the donor profile setup used before publishing listings. No profile was submitted for the screenshot; profile setup is not authenticated sign-in.

## Live URLs

- Repository: https://github.com/MACCUE/pantrypulse-api
- Deployed frontend: https://pantrypulse-web.onrender.com
- Deployed API: https://pantrypulse-api-29co.onrender.com
- API health: https://pantrypulse-api-29co.onrender.com/health

The live database currently contains clearly labeled demo users and a completed demo pickup for coursework verification. The displayed impact totals (1 pickup, 0.5 kg saved, 2 meals equivalent) are demonstration data, not real community impact.
