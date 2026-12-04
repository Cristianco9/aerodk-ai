# ADR 0005: Orchestrate the application with Docker Compose

- Status: Accepted
- Date: 2026-12-04

## Context

Local development and self-hosted deployment need a repeatable startup path for Django, Next.js, PostgreSQL, Redis, and the asynchronous worker, with independent process lifecycles.

## Decision

Use one Compose project with one service per process and persistent named volumes. Keep PostgreSQL, Redis, and the worker on an internal backend network. Attach only the API and frontend to the app-access network and bind their host ports to loopback. Use a separate production overlay and a production WSGI server.

## Consequences

The development stack starts with `docker compose up --build -d`. A production deployment still needs an external TLS reverse proxy, managed secrets, backup retention, and operational monitoring; Compose does not provision those services.
