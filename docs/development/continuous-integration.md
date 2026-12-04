# Continuous integration

The GitHub Actions workflow in `.github/workflows/ci.yml` runs for pull requests, pushes to `main`, manual dispatches, and every Monday. It uses PostgreSQL 17 and Redis 7 service containers and grants the workflow read-only repository contents permission.

The quality job installs both development and production Python dependencies, checks development and production Django configuration plus migration consistency, runs backend, machine-learning, and public-cohort fetcher tests, scans Python source with Bandit, scans Python development and production requirements and npm dependencies for known vulnerabilities, type-checks and builds the frontend, validates Docker Compose, and builds the development and production backend images. CI credentials are temporary values used only by its isolated services; production secrets are not configured or used by this workflow.

Dependabot checks Python requirements, frontend npm dependencies, and GitHub Actions references weekly. Its proposed updates still pass the same CI checks before they can be merged.

To run the principal checks locally from the repository root:

```sh
docker compose run --build --rm backend python manage.py makemigrations --check --dry-run
docker compose run --build --rm backend python manage.py test
PYTHONPATH=ml/src python -m pytest -q ml/tests
cd frontend && npm ci && npm run typecheck && npm run build
docker compose config --quiet
docker compose --env-file .env.production.example -f docker-compose.yml -f docker-compose.production.yml config --quiet
docker build -f backend/Dockerfile -t aerodk-ai-backend:ci .
docker build -f backend/Dockerfile.production -t aerodk-ai-backend:production-ci .
docker build -f frontend/Dockerfile -t aerodk-ai-frontend:ci .
```

Dependency scans require registry access. Run `pip-audit -r backend/requirements/development.txt` after installing the Python requirements and `npm audit --audit-level=high` from `frontend/` to reproduce those checks locally.

The Python security scan is `bandit -r backend/apps backend/config scripts -ll`; it reports medium and high severity findings and is also available after installing the development requirements.
