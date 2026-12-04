# AeroDK AI

AeroDK AI is a modular aerospace analytics platform. The repository separates the Django API (`backend/`), the web client (`frontend/`), and scientific computing (`ml/`).

The complete versioned API contract is maintained in [OpenAPI 3.1](postman/specs/aerodk-ai.openapi.yaml).

Major service-boundary and technology choices are recorded in the [architecture decision records](docs/architecture/decisions/README.md).

## Development foundation

The Compose stack runs Django 5.2 on Python 3.13, PostgreSQL 17, Redis, a Celery worker, and the Next.js web client. PostgreSQL data persists in the `postgres_data` volume. The backend waits for PostgreSQL health, applies Django migrations, and exposes `/health/`, which returns HTTP 200 only when the database can answer a query.

Start the application stack with:

```sh
docker compose up --build -d
```

Check service health and the API endpoint:

```sh
docker compose ps
curl http://127.0.0.1:8000/health/
```

The endpoint responds with `{"status":"ok","database":"ok"}` when both Django and PostgreSQL are available. To stop services while preserving the database volume, run `docker compose down`. To remove the local database too, run `docker compose down -v`.

The base Compose stack uses local-only development defaults. For customized local settings, copy `.env.example` to `.env`. Do not use those defaults or Django's development server for a shared deployment. A separate production runtime profile uses a non-root Gunicorn backend image and requires explicit secrets; it expects a TLS reverse proxy in front of loopback-bound app ports. See [the production runbook](docs/deployment/production.md) before using it. Environment files are excluded from Git; only the example templates are tracked.

Pull requests run Django and ML tests, frontend type checks and builds, dependency vulnerability scans, Compose validation, and Docker image builds. See [the CI guide](docs/development/continuous-integration.md) for the workflow and local commands.

The frontend is available at <http://localhost:3000>. It includes secure account flows, a live workspace overview with catalog, data, model, and prediction totals, recent training and prediction activity, searchable satellite and science data explorers, private dataset management, the model laboratory for queued training jobs and registered versions, and a Prediction Center for owner-scoped inference. Frontend setup and its browser-to-Django authentication boundary are described in [frontend/README.md](frontend/README.md).

## Private dataset uploads

Authenticated users can upload validated AeroDK supervised-learning CSV files through `/api/v1/datasets/`. Uploads are capped at 5 MiB and 50,000 rows, are scoped to their owner, and are stored outside any public media route. Compose persists them in the `dataset_uploads` volume. The accepted schema and validation rules are documented in [docs/api/datasets.md](docs/api/datasets.md). `docker compose down -v` removes uploaded files along with the database volume.

## ML data preparation

The independent NumPy package under `ml/src/aerodecay/data/` loads the same supervised CSV contract, groups train/validation/test splits by satellite, and fits feature scaling from training rows only. Setup, usage, ablation, and scientific limits are documented in [docs/machine-learning/data-preparation.md](docs/machine-learning/data-preparation.md).

The hand-built NumPy MLP regressor provides a seeded 10→32→16→1 forward pass and manual MSE backpropagation. See [docs/machine-learning/mlp.md](docs/machine-learning/mlp.md) for its API and scope.

Mini-batch optimization, validation-based early stopping, and safe model-parameter checkpoints are documented in [docs/machine-learning/training.md](docs/machine-learning/training.md).

Test-set MAE, RMSE, R², residual summaries by satellite, persistence and linear baselines, and SVG diagnostic plots are covered in [docs/machine-learning/evaluation.md](docs/machine-learning/evaluation.md).

The `aerodecay.experiments` package runs reproducible full-feature and orbital-only ablations, records dataset identity and configuration, and can persist best-epoch artifacts. See [docs/machine-learning/experiments.md](docs/machine-learning/experiments.md).

Successful account, dataset, prediction, and training actions are recorded in a read-only audit event stream. See [docs/security/authentication.md](docs/security/authentication.md) for its scope and data-retention limits.

Trained model versions can be registered with private artifacts, dataset lineage, metrics, and controlled activation. The authenticated read API is documented in [docs/api/models.md](docs/api/models.md).

Asynchronous, resource-limited training jobs run through Celery and Redis, with the Django API handling authorization and lifecycle state. See [docs/api/training-jobs.md](docs/api/training-jobs.md).

Authenticated inference runs active owned MLP versions using their saved training scaler, validates artifact integrity, and stores private prediction history. See [docs/api/predictions.md](docs/api/predictions.md).

Staff can bulk-import historical 2-line or 3-line TLE text catalogs with the `import_tle` management command. It validates raw records, resolves satellites by NORAD catalog number, reports malformed and unknown records, and skips duplicate epochs. See [docs/api/orbital-data.md](docs/api/orbital-data.md) for a dry-run example and source provenance guidance.

Staff can also import observed daily F10.7 and Ap averages from CelesTrak Space Weather CSV files with the `import_space_weather` command. It skips predicted, interpolated, or incomplete rows and preserves fractional Ap averages. See [docs/api/space-weather.md](docs/api/space-weather.md) for source semantics and a dry-run example.

The independent ML package joins stored orbital and lagged daily weather records into the supervised dataset contract. `build_supervised_rows()` creates a target at the selected horizon from a nearby TLE or bounded interpolation between bracketing TLEs; it reports interpolated labels and missing joins. See [docs/machine-learning/data-preparation.md](docs/machine-learning/data-preparation.md) for the time-lag and target-label policies and [the public cohort workflow](docs/machine-learning/public-data-cohort.md) for a repeatable 20-satellite historical data fetch.

ML evaluation supports both satellite-held-out splits and chronological splits that purge target windows crossing time boundaries. The chronological utility is documented in [the data preparation guide](docs/machine-learning/data-preparation.md); current queued training continues to use satellite-held-out splits.
