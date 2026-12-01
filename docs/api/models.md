# Model registry API

The authenticated, read-only registry exposes model versions at `/api/v1/models/` and `/api/v1/models/{id}/`. `GET /api/v1/models/{id}/metrics/` returns training, validation, and held-out test metrics. Regular users see only versions they own; staff can inspect all versions. Artifact filesystem paths and file contents are never returned by these endpoints.

Model versions are registered by trusted staff through Django admin. Each record captures its owner, monotonically named version, optional source Dataset relation, dataset version and SHA-256 fingerprint, supported prediction horizon, feature set, architecture, training configuration, train-fitted preprocessing feature names and scaler arrays, metrics, creation time, and a private compressed NumPy artifact. Uploaded filenames are discarded; files are stored under generated model UUID directories, restricted to `.npz`, capped at 100 MiB, and checksummed. Keep private media outside static/public serving.

Use `activate_model_version()` and `deactivate_model_version()` from `apps.predictions.services` to manage deployment selection. At most one version per owner, model name, and horizon can be active; the database enforces this invariant. Deleting a source dataset is blocked while a registry record refers to it, preserving lineage.

The API does not accept model artifacts or training jobs. Model training remains in the independent `ml/` package, and registration/activation is an administrative lifecycle action.
