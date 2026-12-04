# AeroDK web client

The frontend is a Next.js App Router application. It provides sign-in and registration flows, an authenticated dashboard, a searchable satellite catalog explorer, TLE orbital and daily space weather explorers, private dataset management, a model laboratory for training jobs and registered model versions, and a Prediction Center for active model inference. The dashboard shows live record totals where APIs are connected.

## Run with Compose

From the repository root:

```sh
docker compose up --build -d
```

Open <http://localhost:3000> or <http://127.0.0.1:3000>. Compose allows these two local origins for the BFF request-origin check. If you use another host or port, set `APP_ORIGIN` in the root `.env` to the allowed origin (or comma-separated origins). The frontend reaches Django through the private Compose network at `http://backend:8000/api/v1`; browser requests use same-origin `/api/auth/*` route handlers.

## Run the frontend directly

Use Node.js 20.9 or newer. From this directory:

```sh
npm ci
DJANGO_API_URL=http://127.0.0.1:8000/api/v1 npm run dev
```

The API must be running and reachable at `DJANGO_API_URL`. For a production image, build from the repository root with `docker build -f frontend/Dockerfile .`.

## Frontend verification

From this directory, run the fast BFF contract tests and browser journeys with:

```sh
npm ci
npm test
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright launches the Next.js test server on loopback. The
browser tests cover anonymous route protection, login errors, the authenticated
dashboard, client-side registration validation, and sign-out. They stub API
responses so they do not create accounts or depend on external data; direct
BFF request behavior is covered by `npm test`.

## Authentication boundary

The browser submits credentials to the Next.js route handlers. The BFF forwards authentication requests to Django and keeps access and refresh JWTs in `HttpOnly`, `SameSite=Lax` cookies; client JavaScript receives only success or public profile data. Cookie `Secure` follows production mode by default and can be forced with `AUTH_COOKIE_SECURE=true`. Local plain HTTP Compose sets it to false; production deployments must serve HTTPS and enable it. POST handlers reject requests whose Origin differs from the application origin. Session responses are not cached.

The dashboard fetches the current profile and a consolidated workspace overview through the BFF. It shows connected catalog, data, model, and prediction totals, recent training and prediction activity, and reports partial API availability without hiding accessible data. Logout attempts Django token blacklisting and clears both cookies even when the API is unavailable.

The production Compose overlay sets `AUTH_COOKIE_SECURE=true` and uses `APP_ORIGIN` (the exact public HTTPS origin, with no path) to validate BFF POST origins when TLS terminates at an external reverse proxy.

The `/satellites` explorer forwards only supported search, object type, ordering, and pagination parameters to Django's authenticated shared catalog endpoint. It displays catalog identity and enabled state; it does not imply that catalog entries are current orbital observations or operational status.

The `/orbital-data` view searches the satellite catalog before requesting stored observations. Its altitude plot is calculated from TLE mean elements and is explicitly presented as an approximate derived value. Raw TLE lines and source references remain available in each record.

The `/space-weather` view plots paginated daily F10.7 flux and Ap records with optional date bounds. It preserves the reported values and source references and does not interpolate missing days or claim the indices are direct atmospheric drag measurements.

The `/datasets` view uploads the versioned AeroDK supervised CSV schema through the BFF. Django remains authoritative for complete CSV validation and private storage. The page includes a valid sample template, owner-scoped dataset list, validation metadata, prediction horizon, and file fingerprint.

The `/model-lab` view queues bounded training jobs from the caller's validated datasets, monitors job states, supports cancellation while queued or running, and displays test-set metrics from owner-visible model versions. The registry view is read-only; activation remains an administrative deployment action. Training results do not expose per-epoch loss history through the current API.

The `/predictions` page accepts only the exact feature list stored with an active model version, sends estimates through the BFF, and shows the persisted owner-scoped history. Predictions are reported in kilometers with the model horizon, and are explicitly identified as estimates without calibrated uncertainty.
