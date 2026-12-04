# ADR 0006: Keep JWTs behind the Next.js BFF

- Status: Accepted
- Date: 2026-12-04

## Context

The browser needs authenticated access to Django while refresh tokens remain unavailable to client-side JavaScript. The API is only reachable to the frontend through the private Compose service network.

## Decision

Use Next.js route handlers as a backend-for-frontend. Store access and refresh tokens in HttpOnly, SameSite cookies, rotate refresh tokens through Simple JWT, and enforce the configured public origin on POST requests. The BFF forwards authenticated requests server-side.

## Consequences

The browser does not persist JWTs in localStorage. Production must set the canonical `APP_ORIGIN`, enable Secure cookies, and serve HTTPS through the configured reverse proxy. API authorization remains enforced by Django and is not replaced by the BFF.
