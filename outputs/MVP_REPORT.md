# ProfitGuard AI MVP report

## Delivered

- Built a React/Vite dashboard with a local Node/Express API.
- Added CSV/XLSX/XLS upload, local normalization, deterministic sales and return summaries, product rankings, a demand baseline, and an anomaly review queue.
- Added a bounded-memory UCI workbook pipeline. It processes both sheets in batches and exposes product-day aggregates to the browser; customer identifiers are not returned.
- Downloaded and checksummed the official UCI Online Retail II workbook. Provenance and CC BY 4.0 attribution are in `work/data/DATA_PROVENANCE.md`.
- Kept financial arithmetic separate from ML signals. The dataset has no cost or margin fields, so the dashboard reports revenue proxies, never profit.

## Verification

- React production build: `npm run build` passed.
- Node-to-Python upload and cached UCI API integration test: `npm test` passed.
- Python cleaning, dashboard, and model tests: 6 passed.
- Python compile checks passed for the worker, normalizer, and ML module.
- UCI source processed: 1,067,371 valid lines, 53,628 invoices, 5,304 products, 604 transaction dates.
- Chronological 80/20 demand holdout baseline: mean MAE 6.53 units/day across 4,846 evaluated products. This describes the historical UCI sample and trailing-seven-day mean baseline; it does not predict another business.
- Anomaly screening produced 70,016 product-day flags at its heuristic threshold. These are review signals, not verified fraud or loss labels.

## Limitations

- Demand forecasting is a transparent trailing-seven-day mean, not a trained deep-learning model. The experiment uses quantity only.
- The public dataset has no ground-truth anomaly labels, item costs, margins, inventory-on-hand, or audited profit outcomes.
- UCI data are historical records from one retailer. They are not a current-business benchmark.
- Revenue values follow source unit prices; currency is not inferred by the app.
- The default UCI sample is summarized to daily product activity for bounded memory. Uploaded rows are processed temporarily and deleted after analysis.

## Run locally

From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd web
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The API runs locally on port 3001. For production, run `npm run build` and `npm start` from `web/`.

The UCI workbook and checksum metadata are under `work/data/raw/`. If you need to fetch it again, see `work/data/DATA_PROVENANCE.md` and run `python work/data/download_uci_online_retail_ii.py`.

