"""Process a retail workbook/CSV and emit only aggregated or redacted JSON."""
from __future__ import annotations
import json
import sys
import gc
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work" / "cleaning"))
sys.path.insert(0, str(ROOT / "work" / "ml"))
from normalize import normalize_retail_data
from experiments import score_anomalies, forecast_demand, run_experiments


def load_source(path: Path) -> tuple[pd.DataFrame, dict]:
    if path.suffix.lower() in (".xlsx", ".xls"):
        names = pd.ExcelFile(path).sheet_names
        parts, reports = [], []
        for name in names:
            raw = pd.read_excel(path, sheet_name=name)
            normalized, report = normalize_retail_data(raw, source_name=path.name)
            parts.append(normalized)
            reports.append(report)
            del raw, normalized
            gc.collect()
        rows = pd.concat(parts, ignore_index=True)
        audit = dict(reports[0])
        audit["input_rows"] = sum(r["input_rows"] for r in reports)
        audit["valid_rows"] = sum(r["valid_rows"] for r in reports)
        audit["dropped_rows"] = sum(r["dropped_rows"] for r in reports)
        audit["exact_duplicate_rows_retained"] = sum(r["exact_duplicate_rows_retained"] for r in reports)
        audit["null_optional_fields"] = {key: sum(r["null_optional_fields"][key] for r in reports) for key in reports[0]["null_optional_fields"]}
        audit["sheets"] = names
        return rows, audit
    else:
        raw = pd.read_csv(path)
    rows, audit = normalize_retail_data(raw, source_name=path.name)
    audit["sheets"] = []
    return rows, audit


def analyze(path: Path, origin: str) -> dict:
    if path.suffix.lower() in (".xlsx", ".xls"):
        return analyze_workbook_streaming(path, origin)
    frame, audit = load_source(path)
    valid = frame.loc[frame["transaction_at"].notna()].copy()
    returned = valid["is_return"].fillna(False).astype(bool)
    sale_lines = valid.loc[~returned & valid["line_revenue"].gt(0)]
    return_lines = valid.loc[returned]
    metrics = {
        "gross_sales_proxy": float(sale_lines["line_revenue"].sum()),
        "return_value_proxy": float(return_lines["line_revenue"].abs().sum()),
        "net_sales_proxy": float(sale_lines["line_revenue"].sum() - return_lines["line_revenue"].abs().sum()),
        "units_sold": float(sale_lines["quantity"].clip(lower=0).sum()),
        "return_units": float(return_lines["quantity"].abs().sum()),
        "invoices": int(valid["invoice_id"].nunique()),
        "products": int(valid["product_id"].nunique()),
        "valid_rows": int(len(frame)),
    }
    dated = valid.assign(day=valid["transaction_at"].dt.floor("D"))
    daily = dated.groupby("day", as_index=False).agg(
        gross_sales_proxy=("line_revenue", lambda s: float(s[(s > 0) & ~dated.loc[s.index, "is_return"].astype(bool)].sum())),
        return_value_proxy=("line_revenue", lambda s: float(s[dated.loc[s.index, "is_return"].astype(bool)].abs().sum())),
        units_sold=("quantity", lambda s: float(s[(s > 0) & ~dated.loc[s.index, "is_return"].astype(bool)].sum())),
    ).sort_values("day")
    daily["day"] = daily["day"].dt.strftime("%Y-%m-%d")

    base_ranking = sale_lines.groupby("product_id", as_index=False).agg(
        description=("description", "first"),
        gross_sales_proxy=("line_revenue", "sum"),
        units_sold=("quantity", "sum"),
    ).sort_values(["gross_sales_proxy", "units_sold"], ascending=False)
    ret_rank = return_lines.groupby("product_id")["line_revenue"].apply(lambda s: float(s.abs().sum())).rename("return_value_proxy")
    base_ranking = base_ranking.join(ret_rank, on="product_id").fillna({"return_value_proxy": 0})
    top_products = base_ranking.head(12)
    top_ids = set(top_products["product_id"])
    anomalies = score_anomalies(valid)
    flagged = anomalies.loc[anomalies["anomaly_flag"]].sort_values("anomaly_score", ascending=False).head(50)
    anomaly_cols = ["product_id", "description", "quantity", "unit_price", "transaction_at", "line_revenue", "anomaly_score", "anomaly_reason"]
    forecast = forecast_demand(valid.loc[valid["product_id"].isin(top_ids)], horizon=7)
    if not forecast.empty:
        forecast = forecast.merge(top_products[["product_id", "description"]], on="product_id", how="left")
        forecast["date"] = pd.to_datetime(forecast["date"], utc=True).dt.strftime("%Y-%m-%d")
    eval_data = run_experiments(valid, horizon=7)
    eval_rows = eval_data.pop("results")
    if eval_rows:
        eval_mae = sum(row["mae"] for row in eval_rows) / len(eval_rows)
        eval_rmse = sum(row["rmse"] for row in eval_rows) / len(eval_rows)
    else:
        eval_mae = eval_rmse = None
    return {
        "origin": origin,
        "signal_level": "transaction-line",
        "currency_note": "Source currency is not identified by the app; amounts follow source unit prices.",
        "metrics": metrics,
        "audit": audit,
        "daily": daily.to_dict(orient="records"),
        "products": top_products.to_dict(orient="records"),
        "anomalies": flagged[anomaly_cols].to_dict(orient="records"), "anomaly_count": int(anomalies["anomaly_flag"].sum()),
        "forecast": forecast.to_dict(orient="records"),
        "evaluation": {"method": eval_data["forecast_method"], "split": eval_data["split"], "products_evaluated": eval_data["products_evaluated"], "mean_mae_units_per_day": eval_mae, "mean_rmse_units_per_day": eval_rmse},
        "notes": [
            "Gross sales and returns are deterministic selling-price proxies; costs and margins are unavailable.",
            "Anomaly flags are heuristic and are not verified fraud or loss labels.",
            "Forecasts are a trailing-seven-day mean baseline, not a trained deep-learning model.",
            "Customer identifiers are not returned to the browser.",
        ],
    }


def analyze_workbook_streaming(path: Path, origin: str) -> dict:
    """Stream Excel rows in bounded batches, then run analytics on product-days.

    The public UCI workbook is over a million lines. This keeps memory bounded
    and returns daily product signals instead of retaining row-level IDs.
    """
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    print("Workbook opened for bounded streaming analysis", file=sys.stderr, flush=True)
    daily_parts = []
    invoice_ids, product_ids = set(), set()
    counts = {"input_rows": 0, "valid_rows": 0, "dropped_rows": 0, "exact_duplicate_rows_retained": 0}
    null_optional = {"description": 0, "customer_id": 0, "country": 0}
    mapped_columns = {}
    sheet_names = list(workbook.sheetnames)
    batch_size = 12000
    for sheet in workbook.worksheets:
        print(f"Processing sheet: {sheet.title}", file=sys.stderr, flush=True)
        iterator = sheet.iter_rows(values_only=True)
        headers = next(iterator, None)
        if headers is None:
            continue
        headers = [str(h).strip() if h is not None else "" for h in headers]
        batch = []
        for values in iterator:
            if not any(v is not None for v in values):
                continue
            batch.append(values)
            if len(batch) >= batch_size:
                _consume_batch(batch, headers, daily_parts, invoice_ids, product_ids, counts, null_optional, mapped_columns)
                batch.clear()
                if counts["input_rows"] % 120000 < batch_size:
                    print(f"Normalized {counts['input_rows']:,} rows", file=sys.stderr, flush=True)
        if batch:
            _consume_batch(batch, headers, daily_parts, invoice_ids, product_ids, counts, null_optional, mapped_columns)
        del iterator
    workbook.close()

    audit = {
        **counts,
        "null_optional_fields": null_optional,
        "mapped_columns": mapped_columns,
        "sheets": sheet_names,
        "notes": [
            "Excel rows were normalized in bounded batches and summarized to product-day activity.",
            "Missing or unparseable required values are dropped; exact duplicate line items are retained.",
            "Negative quantities and cancellation invoice IDs are treated as returns.",
            "Invoice identifiers are used only for distinct-invoice counts; customer identifier values are omitted from browser responses.",
        ],
    }
    compact = pd.concat(daily_parts, ignore_index=True)
    print(f"Aggregated {counts['valid_rows']:,} rows into product-day analytics", file=sys.stderr, flush=True)
    compact = compact.groupby(["product_id", "transaction_at"], as_index=False).agg(
        description=("description", "first"), quantity=("quantity", "sum"),
        line_revenue=("line_revenue", "sum"), gross_sales_proxy=("gross_sales_proxy", "sum"),
        return_value_proxy=("return_value_proxy", "sum"), units_sold=("units_sold", "sum"),
        return_units=("return_units", "sum"),
    )
    compact["description"] = compact["description"].fillna("")
    compact["unit_price"] = 1.0
    compact["is_return"] = False
    metrics = {
        "gross_sales_proxy": float(compact["gross_sales_proxy"].sum()),
        "return_value_proxy": float(compact["return_value_proxy"].sum()),
        "net_sales_proxy": float(compact["gross_sales_proxy"].sum() - compact["return_value_proxy"].sum()),
        "units_sold": float(compact["units_sold"].sum()),
        "return_units": float(compact["return_units"].sum()),
        "invoices": len(invoice_ids), "products": len(product_ids), "valid_rows": counts["valid_rows"],
    }
    daily = compact.groupby("transaction_at", as_index=False).agg(
        gross_sales_proxy=("gross_sales_proxy", "sum"), return_value_proxy=("return_value_proxy", "sum"),
        units_sold=("units_sold", "sum"), return_units=("return_units", "sum"),
    ).rename(columns={"transaction_at": "day"}).sort_values("day")
    daily["day"] = daily["day"].dt.strftime("%Y-%m-%d")
    ranking = compact.groupby("product_id", as_index=False).agg(
        description=("description", "first"), gross_sales_proxy=("gross_sales_proxy", "sum"),
        units_sold=("units_sold", "sum"), return_value_proxy=("return_value_proxy", "sum"),
    ).sort_values(["gross_sales_proxy", "units_sold"], ascending=False)
    products = ranking.head(50)
    top_ids = set(ranking.head(12)["product_id"])
    anomalies = score_anomalies(compact)
    print("Anomaly screening complete", file=sys.stderr, flush=True)
    anomaly_count = int(anomalies["anomaly_flag"].sum())
    flagged = anomalies.loc[anomalies["anomaly_flag"]].sort_values("anomaly_score", ascending=False).head(50)
    anomaly_cols = ["product_id", "description", "quantity", "unit_price", "transaction_at", "line_revenue", "anomaly_score", "anomaly_reason"]
    forecast = forecast_demand(compact.loc[compact["product_id"].isin(top_ids)], horizon=7)
    if not forecast.empty:
        forecast = forecast.merge(products[["product_id", "description"]], on="product_id", how="left")
        forecast["date"] = pd.to_datetime(forecast["date"], utc=True).dt.strftime("%Y-%m-%d")
    evaluation = run_experiments(compact)
    eval_rows = evaluation.pop("results")
    return {
        "origin": origin, "signal_level": "product-day",
        "currency_note": "Source currency is not identified by the app; amounts follow source unit prices.",
        "metrics": metrics, "audit": audit, "daily": daily.to_dict(orient="records"),
        "products": products.to_dict(orient="records"), "anomalies": flagged[anomaly_cols].to_dict(orient="records"), "anomaly_count": anomaly_count,
        "forecast": forecast.to_dict(orient="records"),
        "evaluation": {"method": evaluation["forecast_method"], "split": evaluation["split"],
                       "products_evaluated": evaluation["products_evaluated"],
                       "mean_mae_units_per_day": (sum(r["mae"] for r in eval_rows) / len(eval_rows)) if eval_rows else None,
                       "mean_rmse_units_per_day": (sum(r["rmse"] for r in eval_rows) / len(eval_rows)) if eval_rows else None},
        "notes": ["Gross sales and returns are deterministic selling-price proxies; costs and margins are unavailable.",
                  "Anomaly flags are heuristic and are not verified fraud or loss labels.",
                  "Forecasts are a trailing-seven-day mean baseline, not a trained deep-learning model.",
                  "Public workbook was processed in product-day batches; customer IDs are not returned to the browser."],
    }


def _consume_batch(batch, headers, daily_parts, invoice_ids, product_ids, counts, null_optional, mapped_columns):
    raw = pd.DataFrame(batch, columns=headers)
    frame, report = normalize_retail_data(raw)
    for key in ("input_rows", "valid_rows", "dropped_rows", "exact_duplicate_rows_retained"):
        counts[key] += report[key]
    for key, value in report["null_optional_fields"].items():
        null_optional[key] += value
    if not mapped_columns:
        mapped_columns.update(report["mapped_columns"])
    invoice_ids.update(frame["invoice_id"].dropna().astype(str).unique())
    product_ids.update(frame["product_id"].dropna().astype(str).unique())
    returned = frame["is_return"].fillna(False).astype(bool)
    frame["day"] = frame["transaction_at"].dt.floor("D")
    frame["units_sold"] = frame["quantity"].clip(lower=0).where(~returned, 0)
    frame["return_units"] = frame["quantity"].abs().where(returned, 0)
    frame["gross_sales_proxy"] = frame["line_revenue"].where(~returned & frame["line_revenue"].gt(0), 0)
    frame["return_value_proxy"] = frame["line_revenue"].abs().where(returned, 0)
    frame["quantity"] = frame["units_sold"]
    compact = frame.groupby(["product_id", "day"], as_index=False).agg(
        description=("description", "first"), quantity=("quantity", "sum"),
        line_revenue=("line_revenue", "sum"), gross_sales_proxy=("gross_sales_proxy", "sum"),
        return_value_proxy=("return_value_proxy", "sum"), units_sold=("units_sold", "sum"),
        return_units=("return_units", "sum"),
    ).rename(columns={"day": "transaction_at"})
    daily_parts.append(compact)

if __name__ == "__main__":
    src = Path(sys.argv[1])
    origin = sys.argv[2] if len(sys.argv) > 2 else src.name
    result = analyze(src, origin)
    rendered = json.dumps(result, default=str, allow_nan=False)
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

