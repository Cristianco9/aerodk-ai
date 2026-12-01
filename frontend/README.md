# AeroDK web client

The frontend is a Next.js App Router application. It provides sign-in and registration flows, an authenticated dashboard, and a searchable satellite catalog explorer. Dashboard measurements and orbital history remain explicitly unavailable until their API modules are connected.

## Run with Compose

From the repository root:

```sh
docker compose up --build -d
```

Open <http://localhost:3000>. The frontend reaches Django through the private Compose network at `http://backend:8000/api/v1`; browser requests use same-origin `/api/auth/*` route handlers.

## Run the frontend directly

Use Node.js 20.9 or newer. From this directory:

```sh
npm ci
DJANGO_API_URL=http://127.0.0.1:8000/api/v1 npm run dev
```

The API must be running and reachable at `DJANGO_API_URL`. For a production image, build from the repository root with `docker build -f frontend/Dockerfile .`.

## Authentication boundary

The browser submits credentials to the Next.js route handlers. The BFF forwards authentication requests to Django and keeps access and refresh JWTs in `HttpOnly`, `SameSite=Lax` cookies; client JavaScript receives only success or public profile data. Cookie `Secure` follows production mode by default and can be forced with `AUTH_COOKIE_SECURE=true`. Local plain HTTP Compose sets it to false; production deployments must serve HTTPS and enable it. POST handlers reject requests whose Origin differs from the application origin. Session responses are not cached.

The dashboard fetches the current profile through the BFF. Logout attempts Django token blacklisting and clears both cookies even when the API is unavailable.

The `/satellites` explorer forwards only supported search, object type, ordering, and pagination parameters to Django's authenticated shared catalog endpoint. It displays catalog identity and enabled state; it does not imply that catalog entries are current orbital observations or operational status.
