# Training jobs

Training runs execute in a Celery worker, never inside the API request. Docker Compose provides Redis as the broker and a single-concurrency worker; the worker shares the private dataset/artifact volume and imports the standalone NumPy engine from `ml/src/`.

Authenticated endpoints are owner-scoped for reads. Only accounts with the `researcher` or `administrator` role (or Django superusers) may submit and cancel training jobs. New registrations default to `standard_user`; an authorized operator assigns elevated application roles in Django admin. The role is not writable through registration or profile endpoints.

- `POST /api/v1/training-jobs/` accepts an owned validated `dataset` id, `name`, `feature_set` (`full` or `orbital_only`), and optional `seed`, `epochs`, `batch_size`, `patience`, and `learning_rate`. It returns HTTP 202 with a `QUEUED` job.
- `GET /api/v1/training-jobs/` lists the caller's jobs.
- `GET /api/v1/training-jobs/{public_id}/` returns one caller-owned job.
- `POST /api/v1/training-jobs/{public_id}/cancel/` cancels queued work or requests cooperative cancellation at the next epoch boundary for a running job.

Job creation and cancellation are limited to five requests per hour per authenticated account; status list and detail reads do not consume this quota. At most three queued/running/cancellation-requested jobs may exist per account. Parameter caps are 500 epochs, batch size 512, patience 50, and learning rate 0.1. A submitted dataset must belong to the caller and meet the validated CSV contract. The worker runs the chosen feature set with train-only scaling, chooses the best epoch on validation loss, computes held-out metrics, stores a private checksummed model artifact and registry entry, then marks the job `SUCCEEDED`. Failures expose a generic message to the API; detailed exceptions stay in worker logs with the job identifier.

The job record keeps dataset, feature-set, configuration, timestamps, status, and model-version traceability. Deleting a referenced dataset or model version is prevented by database relationships. Development deployments should bring up the worker with `docker compose up --build -d`; API requests can be accepted only while Redis is reachable, otherwise the job is marked failed with a queue error.
