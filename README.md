# ProfitGuard AI

Local retail transaction dashboard built with React, Vite, and a Node/Express API. The API calls Python cleaning and analytics modules. It defaults to a privacy-reduced summary of UCI Online Retail II and supports CSV/XLSX/XLS uploads.

## Run in development

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cd web
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. The API runs on port 3001. For production, run `npm run build` then `npm start` from `web/`.

## Deploy on Render

Deploy this as one Docker web service from the repository root. The root `Dockerfile` installs Node and Python, builds the React frontend, and starts the API. Configure the service health check path as `/api/health`; the container sets `HOST=0.0.0.0` and reads Render's assigned `PORT`. The raw historical workbook is excluded from the image; the privacy-reduced demo summary remains available.

## Financial and model limits

Gross sales and returns are deterministic selling-price proxies. The source has no item costs or margins, so the app does not calculate profit. Anomaly flags are heuristic review signals without verified fraud labels. Demand uses a trailing-seven-day mean baseline, not a trained deep-learning model. Dataset provenance, license, checksum, and limitations are in `work/data/DATA_PROVENANCE.md`.

## Tests

```powershell
python -m unittest discover -s tests -v
cd web
npm test
npm run build
```

See `outputs/MVP_REPORT.md` for evaluation results and limitations.
