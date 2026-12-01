# Authentication and authorization

## API routes

- `POST /api/v1/auth/register/` creates an account after password validation and confirmation.
- `POST /api/v1/auth/token/` accepts a username and password and issues an access/refresh token pair.
- `POST /api/v1/auth/token/refresh/` rotates the refresh token and blacklists the previous one.
- `POST /api/v1/auth/logout/` requires a bearer access token and blacklists that same user's refresh token.
- `GET` and `PATCH /api/v1/auth/profile/` expose only the authenticated user's profile. Username and account ID are read-only.

## Token and access controls

Access tokens last 10 minutes. Refresh tokens last one day, rotate on use, and are stored in Django SimpleJWT's blacklist tables after rotation or logout. Login, refresh, logout, and registration endpoints have scoped DRF rate limits. Passwords are write-only, validated with Django's configured password validators, and stored through Django's password hashing APIs.

The API authenticates protected routes with bearer JWTs. The Django admin continues to use Django's session authentication. The future Next.js BFF should keep refresh tokens in secure, HttpOnly, SameSite cookies and should not store long-lived tokens in browser localStorage. This backend module does not yet implement the BFF or cookie transport.

Registration is open in this development stage. Role-specific domain permissions will be attached to resource actions when those APIs are introduced; current protected profile operations are self-scoped, and Django's built-in staff/superuser flags remain the admin authority.
