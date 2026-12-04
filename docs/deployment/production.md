# Production runtime profile

The production overlay replaces the Django development server with a separate image that runs Gunicorn as an unprivileged user. WhiteNoise serves Django admin static assets collected into the image. Dataset uploads and registered model artifacts stay on the private `dataset_uploads` volume. The frontend and backend ports remain bound to host loopback; an external TLS reverse proxy must route public HTTPS traffic to the frontend and redirect public HTTP to HTTPS.

The frontend and backend join `app_access_network` for loopback-published host access and `backend_network` for private service-to-service traffic. PostgreSQL, Redis, and the worker join only the internal `backend_network`; the database has no published host port. The frontend health check requests its local login page, while the backend health check validates database connectivity.

This Compose profile does not provision certificates, a public reverse proxy, cloud secrets, or managed PostgreSQL. Backup and restore scripts are provided, but scheduling, off-host encryption, retention, and recovery drills remain operator responsibilities. Do not expose the backend or frontend container ports directly to the internet.

## Configure and start

1. Copy `.env.production.example` to `.env.production` and replace every `replace-me` value. Generate a Django key with `python -c 'import secrets; print(secrets.token_urlsafe(64))'`. Use a unique database password and URL-encode reserved characters in `DATABASE_URL`.
2. Set `ALLOWED_HOSTS` to hostnames only, `CSRF_TRUSTED_ORIGINS` to trusted HTTPS origins, and `APP_ORIGIN` to the canonical public origin with no path.
3. Configure the reverse proxy to preserve the public `Host`, set or overwrite `X-Forwarded-Proto`, impose request/body limits for dataset uploads, add HTTP-to-HTTPS redirection and the `Strict-Transport-Security` header, and keep ports 3000 and 8000 private. `SECURE_PROXY_SSL_HEADER` trusts that proxy header; never forward a client-supplied value unchanged.
4. Check the merged configuration and build both images:

```sh
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml config --quiet
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml build
```

If upgrading an existing development volume, change the private uploads volume owner once before starting the non-root backend. The command runs the production image as root only for that ownership repair:

```sh
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml run --rm --user 0 backend chown -R 10001:10001 /app/private_media
```

Apply migrations as a one-off release step, then start the services:

```sh
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml run --rm backend python manage.py migrate --noinput
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml up -d
docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml ps
```

The backend health check probes `/health/` over the private container network. From the host, `curl http://127.0.0.1:8000/health/` checks that Django and PostgreSQL respond. Public users should reach the frontend only through the configured HTTPS proxy.

## Security behavior and limitations

Production settings reject empty or placeholder secrets, missing host configuration, and non-PostgreSQL database URLs. They enable secure cookies, SSL redirects, HSTS, content-type sniffing protection, frame denial, and WhiteNoise's compressed manifest storage. HSTS preload is deliberately disabled until every subdomain is confirmed HTTPS-only. `/api/` and `/health/` are exempt from Django's SSL redirect because the private BFF-to-backend and health-check connections use the internal HTTP network; the public proxy must enforce HTTPS before routing external traffic. Django trusts `X-Forwarded-Proto` only for deciding whether a proxied request is secure.

Scoped API throttle counters use Redis database 2, separate from the Celery broker (database 0) and result backend (database 1). This lets production Gunicorn workers share counters; `REDIS_CACHE_URL` can point to a protected external Redis endpoint when required. The configured quotas are best-effort application controls, not edge-level denial-of-service protection.

The BFF compares POST `Origin` values to `APP_ORIGIN`, avoiding dependence on internal request URLs when TLS terminates before Next.js. `APP_ORIGIN` must exactly describe the public site origin. `AUTH_COOKIE_SECURE` is always enabled by this overlay.

Gunicorn access logs include method, path without query parameters, response status, and duration. They omit request bodies, query strings, and client IP addresses. Application logs go to container output. Configure host-level collection and access controls for retained logs.

HSTS is set to one year by default. Enable this profile only after HTTPS is continuously available for the configured domain and subdomains. The deployment profile is a production runtime foundation; it does not replace a security review, external proxy configuration, secret rotation, or disaster-recovery planning.

## Database and private-file backups

The PostgreSQL volume contains account, metadata, audit, and prediction records. The `dataset_uploads` volume contains uploaded datasets and model artifacts; a database dump alone is not a complete backup. The backup script writes a PostgreSQL custom-format dump and a private-file archive into one checksummed bundle. It refuses to run while the backend or worker is accepting writes, so schedule it during a maintenance window and leave those services stopped until the backup finishes.

```sh
scripts/backup-production.sh
scripts/restore-production.sh --verify backups/aerodk-<timestamp>.tar.gz
```

`AERODK_ENV_FILE` and `AERODK_BACKUP_DIR` can override the default environment file and output directory. Copy the bundle to protected off-host storage, encrypt it there, and configure retention outside this repository; the script does not schedule or rotate backups.

For a destructive restore, stop the backend and worker, verify the bundle, then run the restore command and type `RESTORE` at its prompt:

```sh
scripts/restore-production.sh --verify backups/aerodk-<timestamp>.tar.gz
scripts/restore-production.sh --confirm backups/aerodk-<timestamp>.tar.gz
```

Restore replaces the configured database and private media volume. After it finishes, verify account access, dataset listing, model artifact integrity, and inference with a known fixture before restarting backend and worker. Test this procedure against an isolated environment before depending on it for disaster recovery.

### Isolated recovery drill

On 2026-12-04, the backup and restore scripts were exercised in a disposable Compose project with a synthetic PostgreSQL marker row and private-volume file. The archive checksum verification passed. Both values were changed after backup, then `restore-production.sh --confirm` restored the original row and file. The disposable containers, networks, and volumes were removed afterward. This verifies the local archive/restore path; it does not verify a real production dataset, off-host storage, encryption, retention, or recovery time objectives.
