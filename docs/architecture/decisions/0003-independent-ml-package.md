# ADR 0003: Keep AeroDecay independent from Django

- Status: Accepted
- Date: 2026-12-04

## Context

Scientific preprocessing, training, evaluation, and artifact handling need to be reproducible and testable without starting the web application. Training can also be resource intensive and must not run inside an HTTP request.

## Decision

Keep the NumPy implementation in the installable-style `ml/src/aerodecay` package. Django may import its data and inference APIs, while Celery workers run training asynchronously and Django stores authorization, job lifecycle, and model registry state.

## Consequences

The ML package has its own test suite and data contract. Worker tasks cross the boundary using validated dataset files and JSON-compatible configuration; API views do not contain training loops.
