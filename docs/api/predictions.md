# Predictions API

The machine-readable contract for all versioned endpoints is in [`postman/specs/aerodk-ai.openapi.yaml`](../../postman/specs/aerodk-ai.openapi.yaml).

All prediction endpoints require JWT authentication. Records and models are scoped to the authenticated user; attempts to use another user's model receive the same validation response as an unknown model.

## Create a prediction

`POST /api/v1/predictions/`

Request JSON:

```json
{
  "model_version": "<model-version-public-uuid>",
  "features": {
    "altitude_km": 400.0,
    "eccentricity": 0.001,
    "inclination_deg": 51.6,
    "raan_deg": 20.0,
    "mean_motion_rev_per_day": 15.2,
    "bstar": 0.00001,
    "f107_sfu": 120.0,
    "ap_index": 4.0,
    "historical_mean_motion_delta_rev_per_day": 0.0001,
    "hours_since_previous_tle": 24.0
  }
}
```

For an `orbital_only` model, omit `f107_sfu` and `ap_index`. The feature keys must exactly match the model's stored preprocessing feature list; each value must be a finite JSON number. Only an active model version owned by the caller is accepted. The API applies the scaler values fitted on that model's training partition and verifies the private model artifact checksum before inference.

Success returns HTTP 201 and a persisted record containing its UUID, model version UUID, estimated `delta_a_km`, `km` units, horizon, submitted features, creation time, and a notice that the value is an estimate and uncertainty is not calibrated. The response never describes a prediction as an observed or guaranteed orbit measurement.

Possible errors include 400 for malformed input, unknown/inactive/foreign models, or missing/extra features; 401 for unauthenticated requests; 429 after the per-account prediction rate limit; and 503 if the registered model artifact or preprocessing metadata cannot be verified or loaded. Inference failures do not create prediction records.

## List and retrieve history

- `GET /api/v1/predictions/` lists the authenticated user's records.
- `GET /api/v1/predictions/{public_id}/` retrieves one record owned by the authenticated user.

An inaccessible or missing record returns 404. Records preserve the exact input feature values and model version used for the estimate. Prediction histories are private to their owner.
