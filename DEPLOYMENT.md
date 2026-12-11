# Deployment Guide

## Current status

The production frontend and API are deployed on Render, with PostgreSQL hosted by Neon. The deployment uses free tiers and may sleep when inactive.

- Frontend: https://pantrypulse-web.onrender.com
- API: https://pantrypulse-api-29co.onrender.com
- Health: https://pantrypulse-api-29co.onrender.com/health

The deployed health, listings, and impact-summary endpoints returned HTTP 200, and requests from the frontend origin were allowed by CORS. A clearly labeled demo donor, recipient, and produce listing were created with reserved `.invalid` email addresses; the one-unit listing was reserved and completed. The API now reports one completed demo pickup, 0.5 kg saved, and 2 meals equivalent. These are demonstration metrics, not real community impact. The listing is claimed with no quantity remaining. The dashboard screenshot is in `docs/screenshots/pantrypulse-dashboard.png`; a fresh live donor-registration screenshot is in `docs/screenshots/pantrypulse-profile-registration.png`. The registration screenshot shows the form only and does not create a profile or demonstrate a completed listing transaction.

The web UI now creates donor or recipient profiles and uses API-generated IDs automatically. Profiles are browser-local and do not have password sign-in or verified email; this is profile registration, not production authentication.

![PantryPulse dashboard](docs/screenshots/pantrypulse-dashboard.png)

![Live PantryPulse donor profile registration form](docs/screenshots/pantrypulse-profile-registration.png)

The steps below apply to any host that supports a Node.js service, PostgreSQL, and static-site hosting.

## Deploy the API

1. Provision a PostgreSQL database and a Node.js 20+ application service with the repository as its source.
2. Set the API service's working directory to the repository root.
3. Configure these environment variables in the host:

   ```text
   DATABASE_URL=<production-postgresql-url>
   CORS_ORIGINS=<exact-deployed-frontend-origin>
   PORT=<port-provided-by-host>
   OBSERVE_APP_KEY=<optional>
   OBSERVE_APP_SECRET=<optional>
   ```

4. Configure the API build command:

   ```bash
   npm install && npx prisma generate && npm run build
   ```

5. Configure the start command as:

   ```bash
   npm run start:prod
   ```

   `start:prod` runs `prisma migrate deploy` before starting the compiled API.
6. Deploy and verify `https://<api-host>/health` returns:

   ```json
   {"status":"ok","service":"pantrypulse-api"}
   ```

## Frontend deployment

1. Set `VITE_API_URL=https://<api-host>` in the frontend build environment.
2. Build the client:

   ```bash
   cd client
   npm install
   npm run build
   ```

3. Configure a static-site host to use `client` as its project/root directory, `npm run build` as its build command, and `dist` as its publish directory.
4. Configure the SPA fallback/rewrite to serve `index.html`.
5. Verify:
   - The deployed root URL renders the PantryPulse dashboard
   - The API `/health` endpoint responds successfully
   - Listings and impact totals load
   - Reservation and pickup completion calls succeed

## CORS

Set `CORS_ORIGINS` to the exact deployed frontend origin. Separate multiple origins with commas:

```text
CORS_ORIGINS=https://pantrypulse.example.com,https://www.pantrypulse.example.com
```

Do not use a trailing slash in origin values.

## Database migrations

If migrations need to be run separately, use the production `DATABASE_URL`:

```bash
npx prisma migrate deploy
```

## Verification checklist

- [x] API health endpoint returns HTTP 200
- [x] `DATABASE_URL` connects successfully
- [x] Prisma migrations complete
- [ ] Frontend loads and calls the deployed API
- [x] CORS permits the frontend origin
- [x] Listing creation succeeds
- [x] Reservation decrements stock
- [x] Pickup completion creates impact data
- [x] Impact summary updates
- [ ] Screenshots of the deployed app are captured and linked in the README

## Common issues

- **API crashes at startup:** verify `DATABASE_URL` and run `npx prisma generate`.
- **CORS error:** add the exact frontend origin to `CORS_ORIGINS`.
- **Deep links return 404:** enable the static-host SPA rewrite.
- **Database schema mismatch:** run `npx prisma migrate deploy`.
- **No impact data:** only completed reservations create impact logs.
