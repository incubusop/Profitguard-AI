# Dashboard summaries

`visualizations.py` contains renderer-independent pandas functions shared by the React API pipeline and Python checks:

- `daily_summary(frame)` returns daily gross sales, returns, net proxy, sold units, and returned units.
- `product_ranking(frame)` ranks products by gross sales proxy and sold units while retaining return-value proxy.

All amounts are source-price revenue proxies. The public source has no costs, margins, or audited profit fields.
