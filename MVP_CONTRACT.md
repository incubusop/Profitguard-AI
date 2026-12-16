# ProfitGuard AI — MVP contract

## Product
A local retail transaction analytics MVP. Upload line-item CSV/XLSX, inspect deterministic sales/profit proxies, anomaly flags and a short-horizon demand baseline. Public UCI data is for demonstration only and is not a proxy for a live business.

## Unified schema (one row per transaction line)
- `invoice_id` (string)
- `product_id` (string)
- `description` (string, nullable)
- `quantity` (number; signed source quantity retained)
- `unit_price` (number; source currency unit price)
- `transaction_at` (ISO timestamp)
- `customer_id` (string, nullable)
- `country` (string, nullable)
- `line_revenue` (quantity * unit_price; signed; deterministic)
- `is_return` (boolean; derived from negative quantity or cancellation invoice)
- `source_row` (integer)

## Guardrails
No source data field is cost or margin. Do not call revenue “profit”; label it revenue / gross sales proxy and state margin is unavailable. No anomaly ground truth is supplied; evaluation must be time-split and/or synthetic injected anomalies with their origin clearly disclosed. Dashboard explanations are descriptive and not financial advice.

## Layout
- `work/data`: provenance/download instructions and source assets
- `work/cleaning`: schema normalization and synthetic fixture
- `work/ml`: reproducible experiments and evaluation
- `web`: React/Vite frontend and Node/Express API
- `work/api`: Python normalization, aggregation, and model worker
- `work/dashboard`: renderer-independent summaries and analytics
- `outputs`: final quickstart and MVP report

