# ADR 0002: Use PostgreSQL for persistent application data

- Status: Accepted
- Date: 2026-12-04

## Context

The platform stores users, scientific observations, dataset provenance, model versions, prediction history, training jobs, and audit events. These records need transactions, constraints, indexes, and protected relationships.

## Decision

Use PostgreSQL 17 through Django's ORM. Keep the database on the internal Compose network and persist it in a named volume.

## Consequences

Schema changes are tracked as Django migrations and integrity is enforced in the database where practical. Backups must include both a PostgreSQL dump and private media because uploaded data and model artifacts live in a separate volume. Production does not publish the PostgreSQL port.
