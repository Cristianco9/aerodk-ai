# Authentication and authorization

## Account roles

New self-registered accounts receive the `standard_user` role. `researcher` and `administrator` roles are assigned by an authorized operator through Django admin. The public registration and profile APIs never accept role changes, and profile responses expose the current role for client-side interface decisions. API permissions remain authoritative: only researchers, administrators, and Django superusers may submit or cancel resource-consuming training jobs. Job reads and all private data remain owner-scoped.

## API routes

- `POST /api/v1/auth/register/` creates an account after password validation and confirmation.
- `POST /api/v1/auth/token/` accepts a username and password and issues an access/refresh token pair.
- `POST /api/v1/auth/token/refresh/` rotates the refresh token and blacklists the previous one.
- `POST /api/v1/auth/logout/` requires a bearer access token and blacklists that same user's refresh token.
- `GET` and `PATCH /api/v1/auth/profile/` expose only the authenticated user's profile. Username and account ID are read-only.

## Token and access controls

Access tokens last 10 minutes. Refresh tokens last one day, rotate on use, and are stored in Django SimpleJWT's blacklist tables after rotation or logout. Login, refresh, logout, registration, dataset upload, prediction, and training submission endpoints have scoped DRF rate limits. Production stores throttle counters in Redis database 2 so Gunicorn workers share them. These application quotas reduce routine abuse and costly submissions, but DRF throttling is approximate under concurrency and is not a substitute for edge-level denial-of-service protection. Passwords are write-only, validated with Django's configured password validators, and stored through Django's password hashing APIs.

The API authenticates protected routes with bearer JWTs. The Django admin continues to use Django's session authentication. The Next.js BFF keeps access and refresh tokens in HttpOnly, SameSite cookies and does not store tokens in browser localStorage. Production deployments must enable Secure cookies and serve the frontend over HTTPS. The BFF proxies authenticated requests without exposing token values to client JavaScript.

Registration is open in this development stage. User roles govern application capabilities while Django's built-in staff/superuser flags separately govern Django admin access. A researcher role does not grant Django admin access.

## Audit events

Successful account registration, login, logout, profile updates, private dataset uploads, prediction creation, training-job creation or cancellation, and model-version registration are recorded in the append-only `audit_auditevent` table. Each event stores the actor when known, event type, target type and identifier, timestamp, and explicitly selected metadata. The event stream does not store passwords, tokens, uploaded file contents, prediction feature vectors, or training configuration. Staff with audit view access can inspect events in Django admin; add, edit, and delete operations are disabled there. No retention or rotation policy is configured yet, so records remain in PostgreSQL until an operator defines one.
