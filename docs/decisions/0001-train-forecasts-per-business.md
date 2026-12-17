# 0001. Train and run forecasts per business

Status: accepted

## Context

Every business is a separate tenant. The forecast reads sales and writes
results for products, and a product belongs to exactly one business. There were
two ways to run it:

1. One pooled run over every business's sales at once.
2. One run per business, reading only that business's sales.

The pooled run was still in the code (`run_prediction_pipeline`) next to the
per-business run, and the README described the pooled behaviour.

## Decision

The model is trained and run **per business**: `ForecastingService.run_for_business`
reads only that business's `DailySales`, and `manage.py run_forecast` loops over
the businesses one by one. The pooled run and its helper were removed.

- A business's forecasts never depend on another business's sales. A test
  checks that a very busy shop does not change the forecast of a quiet one.
- A business with little history gets the fallback forecast (recent average, no
  interval, confidence 0) and does not stop the others. One business raising an
  error is logged, the remaining businesses still run, and the command exits
  with status 1 at the end.
- Inside one business a single model is still shared by all of its products.
  Sales are divided by each product's recent mean, so slow and fast sellers
  learn from each other.

## Consequences

- Small businesses get weaker models, because they have fewer products and
  weeks to learn from. The fallback and the backtest check protect them: a model
  that loses to "same as last week" is replaced by it.
- Cost grows with the number of businesses, one training per business per run.
- `manage.py evaluate_forecast` now needs `--business <id>` (or `--csv`), so the
  accuracy check cannot mix tenants either.
- If pooled training ever becomes worth it, it needs its own decision: opt-in
  per business, and sales from different businesses must stay unidentifiable.
