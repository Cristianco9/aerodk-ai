# ADR 0001: Use Django REST Framework for the application API

- Status: Accepted
- Date: 2026-12-04

## Context

AeroDK needs a versioned API for users, orbital and weather observations, datasets, model metadata, predictions, and training-job orchestration. These records need relational constraints, migrations, authentication, and an administrative interface.

## Decision

Use Django 5.2 with Django REST Framework as the API and application layer. Keep domain behavior in separate Django apps and put multi-step business operations in service modules where needed.

## Consequences

Django supplies the ORM, migrations, password handling, permissions, and admin used by the product. The API remains a web application and does not own the numerical training implementation. New modules must retain resource-level authorization and serializer validation.
