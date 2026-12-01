# Model evaluation

The independent `aerodecay.evaluation` package reports MAE and RMSE in target units (kilometers for `delta_a_km`), R², residuals defined as prediction minus actual, and optional metric breakdowns by integer satellite ID. R² is returned as NaN for constant actual values because its denominator is zero.

Evaluation should be run once on the held-out test split after model choices are made using training and validation data. Compare the trained MLP with the persistence reference (zero change in semi-major axis) and a manually implemented ordinary least-squares model with an intercept. Fit the linear baseline using training rows only, then use its predictions on the same test rows as the MLP. Use the same prepared feature sets for the orbital-only and orbital-plus-space-weather ablation.

`write_training_svg()` plots train and validation loss from `TrainingResult.history`. `write_evaluation_svg()` writes actual-versus-predicted and residual-versus-actual panels. The SVG output needs no plotting dependency. Grouped errors should be examined alongside sample counts; a satellite with very few rows has a less stable summary. These metrics describe this dataset and split and do not establish operational forecast reliability or calibrated uncertainty.

```python
from aerodecay.evaluation import LinearRegressionBaseline, evaluate_regression, persistence_predictions
from aerodecay.evaluation.visualization import write_evaluation_svg, write_training_svg

test_predictions = model.predict(prepared.x_test)
report = evaluate_regression(prepared.y_test, test_predictions, prepared.satellite_ids["test"])
baseline = LinearRegressionBaseline().fit(prepared.x_train, prepared.y_train)
baseline_report = evaluate_regression(prepared.y_test, baseline.predict(prepared.x_test))
zero_change_report = evaluate_regression(
    prepared.y_test, persistence_predictions(len(prepared.y_test))
)
write_training_svg(training_result.history, "training.svg")
write_evaluation_svg(report.actual, report.predicted, "test-diagnostics.svg")
```
