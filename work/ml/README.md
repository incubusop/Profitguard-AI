# ProfitGuard AI: baseline experiments

`experiments.py` uses only pandas and NumPy. From the repository root, run:

```powershell
python work/ml/experiments.py work/data/retail_unified.csv --output work/ml/evaluation.json
```

Input must use the unified schema documented in `MVP_CONTRACT.md`. Demand forecasts
use a trailing seven calendar-day mean per product, with returns excluded by
clipping negative quantities to zero. The evaluation uses an 80/20 chronological
split per product and reports MAE/RMSE on daily quantity. This is a baseline, not
a trained deep learning model; sparse products with fewer than nine daily points
are omitted from forecast evaluation.

Anomaly scores compare each product's daily signed quantity and revenue proxy to
the preceding 28 calendar observations using a rolling median/MAD robust score.
At least seven prior observations are needed. Scores are descriptive, and the
flag threshold is a heuristic. Revenue uses quantity × unit price and is not
profit. Returns, promotions, new products, stockouts, and seasonality can all
create unusual values; the source contains no anomaly ground truth.

The optional injection check artificially multiplies selected temporal-tail
quantities by 20 and reports detection on those injected rows. That result only
measures recovery of this artificial pattern; it must not be described as fraud
accuracy or evidence of real financial loss. No external labels or outcomes are
created.
