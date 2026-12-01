# AeroDK AI

AeroDK AI is a modular aerospace analytics platform. The repository separates the Django API (`backend/`), the web client (`frontend/`), and scientific computing (`ml/`).

## Development foundation

The initial Compose stack runs Django 5.2 on Python 3.13 and PostgreSQL 17. PostgreSQL data persists in the `postgres_data` volume. The backend waits for PostgreSQL health, applies Django migrations, and exposes `/health/`, which returns HTTP 200 only when the database can answer a query.

Start the backend and database with:

```sh
docker compose up --build -d
```

Check service health and the API endpoint:

```sh
docker compose ps
curl http://127.0.0.1:8000/health/
```

The endpoint responds with `{"status":"ok","database":"ok"}` when both Django and PostgreSQL are available. To stop services while preserving the database volume, run `docker compose down`. To remove the local database too, run `docker compose down -v`.

Compose includes local-only development defaults. For customized local settings, copy `.env.example` to `.env`. Do not use the development defaults or Django's development server for a shared or production deployment. Production settings require an explicit secret key and allowed hosts; production server and deployment configuration are later modules.

The frontend directory is not scaffolded yet, so Compose currently starts only the backend and database.
