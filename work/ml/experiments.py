"""Deterministic retail baselines for ProfitGuard AI.

These methods describe unusual source values and extrapolate recent demand. They
do not identify fraud, estimate profit, or establish financial outcomes.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def _as_frame(df: pd.DataFrame) -> pd.DataFrame:
    required = {"product_id", "quantity", "unit_price", "transaction_at"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
    out = df.copy()
    out["transaction_at"] = pd.to_datetime(out["transaction_at"], errors="coerce", utc=True)
    out["quantity"] = pd.to_numeric(out["quantity"], errors="coerce")
    out["unit_price"] = pd.to_numeric(out["unit_price"], errors="coerce")
    return out


def score_anomalies(df: pd.DataFrame, window_days: int = 28,
                    threshold: float = 3.5) -> pd.DataFrame:
    """Score line rows against prior daily product activity only.

    Daily quantity and revenue use rolling median/MAD baselines, shifted one day
    to prevent current-day leakage. Score is max absolute robust z-score. Early
    rows without history receive score 0 and are not flagged.
    """
    if window_days < 2 or threshold <= 0:
        raise ValueError("window_days must be >= 2 and threshold must be positive")
    out = _as_frame(df)
    out["_row"] = np.arange(len(out))
    out["_day"] = out["transaction_at"].dt.floor("D")
    if "line_revenue" in out.columns:
        out["_line_revenue"] = pd.to_numeric(out["line_revenue"], errors="coerce").fillna(0)
    else:
        out["_line_revenue"] = out["quantity"] * out["unit_price"]
    daily = (out.dropna(subset=["product_id", "_day"])
             .groupby(["product_id", "_day"], as_index=False)
             .agg(_qty=("quantity", "sum"), _revenue=("_line_revenue", "sum"))
             .sort_values(["product_id", "_day"]))
    for metric in ("_qty", "_revenue"):
        grouped = daily.groupby("product_id", sort=False)[metric]
        med = grouped.transform(lambda s: s.shift(1).rolling(window_days, min_periods=7).median())
        mad = grouped.transform(lambda s: (s.shift(1) - s.shift(1).rolling(window_days, min_periods=7).median())
                                .abs().rolling(window_days, min_periods=7).median())
        # A flat history has MAD=0; use a small level-aware floor so a sudden
        # non-zero value can still be surfaced instead of silently scored as 0.
        scale_floor = np.maximum(med.abs() * 0.1, 1.0)
        scale = mad.where(mad > 0, scale_floor)
        daily[f"{metric}_z"] = (0.6745 * (daily[metric] - med) / scale)
        daily[f"{metric}_z"] = daily[f"{metric}_z"].replace([np.inf, -np.inf], np.nan).fillna(0)
    daily["_score"] = daily[["_qty_z", "_revenue_z"]].abs().max(axis=1)
    day_scores = daily[["product_id", "_day", "_score"]]
    out = out.merge(day_scores, how="left", on=["product_id", "_day"], sort=False)
    out["anomaly_score"] = out["_score"].fillna(0).astype(float)
    out["anomaly_flag"] = out["anomaly_score"] >= threshold
    out["anomaly_reason"] = np.where(out["anomaly_flag"], "Daily product quantity or revenue differs from prior baseline", "")
    return out.drop(columns=["_row", "_day", "_line_revenue", "_score"], errors="ignore")


def forecast_demand(df: pd.DataFrame, horizon: int = 7) -> pd.DataFrame:
    """Forecast next dates per product with a trailing-seven-day mean baseline.

    Returns one row per product/date with `forecast_quantity`. Returns/cancellations
    remain signed in input but are excluded from demand (positive sales only).
    """
    if horizon < 1:
        raise ValueError("horizon must be at least 1")
    data = _as_frame(df).dropna(subset=["product_id", "transaction_at"])
    if data.empty:
        return pd.DataFrame(columns=["product_id", "date", "forecast_quantity"])
    data["date"] = data["transaction_at"].dt.floor("D")
    data["_demand"] = data["quantity"].clip(lower=0)
    daily = data.groupby(["product_id", "date"], as_index=False)["_demand"].sum()
    rows = []
    for product, group in daily.groupby("product_id", sort=True):
        end = group["date"].max()
        history = group.set_index("date")["_demand"].asfreq("D", fill_value=0)
        value = float(history.tail(7).mean())
        for day in pd.date_range(end + pd.Timedelta(days=1), periods=horizon, freq="D", tz="UTC"):
            rows.append({"product_id": product, "date": day, "forecast_quantity": value})
    return pd.DataFrame(rows)


def _mae(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted))) if len(actual) else float("nan")


def run_experiments(df: pd.DataFrame, horizon: int = 7) -> dict:
    """Temporal holdout evaluation of the trailing-7-day forecast baseline."""
    data = _as_frame(df).dropna(subset=["product_id", "transaction_at"])
    data["date"] = data["transaction_at"].dt.floor("D")
    data["demand"] = data["quantity"].clip(lower=0)
    daily = data.groupby(["product_id", "date"], as_index=False)["demand"].sum()
    results = []
    for product, group in daily.groupby("product_id", sort=True):
        series = group.set_index("date")["demand"].asfreq("D", fill_value=0)
        if len(series) < 9:
            continue
        split = max(7, int(len(series) * 0.8))
        if len(series) - split < 1:
            split = len(series) - 1
        actual = series.iloc[split:].to_numpy(dtype=float)
        preds = []
        history = series.iloc[:split].tolist()
        for _ in actual:
            pred = float(np.mean(history[-7:])) if history else 0.0
            preds.append(pred)
            history.append(pred)
        results.append({"product_id": product, "test_days": len(actual),
                        "mae": _mae(actual, np.asarray(preds)),
                        "rmse": float(np.sqrt(np.mean((actual - np.asarray(preds)) ** 2)))})
    return {"forecast_method": "recursive trailing-seven-day mean", "horizon_requested": horizon,
            "split": "chronological 80/20 per product", "products_evaluated": len(results),
            "results": results,
            "note": "Forecast evaluation measures demand quantity only; it is not a profit or financial-outcome estimate."}


def synthetic_anomaly_check(df: pd.DataFrame, fraction: float = 0.1) -> dict:
    """Inject disclosed synthetic spikes in the temporal tail and report detection."""
    data = _as_frame(df)
    data = data.dropna(subset=["transaction_at"]).sort_values("transaction_at").reset_index(drop=True)
    if len(data) < 20:
        return {"status": "insufficient_rows", "note": "Need at least 20 rows for injected-anomaly check."}
    cut = max(1, int(len(data) * (1 - fraction)))
    tail_indices = data.index[cut:]
    count = max(1, int(len(tail_indices) * 0.1)) if len(tail_indices) else 0
    if count == 0:
        return {"status": "insufficient_holdout", "note": "No temporal holdout rows."}
    injected = data.copy()
    chosen = tail_indices[:count]
    injected.loc[chosen, "quantity"] = injected.loc[chosen, "quantity"].abs().clip(lower=1) * 20
    scored = score_anomalies(injected)
    detected = int(scored.loc[chosen, "anomaly_flag"].sum())
    return {"status": "synthetic_injection_only", "temporal_holdout_rows": len(tail_indices),
            "injected_rows": count, "detected_injected_rows": detected,
            "recall_on_injected_rows": detected / count,
            "note": "Injected 20x quantity spikes are artificial labels, not observed fraud or real-world ground truth."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Unified-schema CSV")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    parser.add_argument("--horizon", type=int, default=7)
    args = parser.parse_args()
    data = pd.read_csv(args.csv)
    report = {"forecast": run_experiments(data, args.horizon),
              "synthetic_anomaly_check": synthetic_anomaly_check(data)}
    import json
    rendered = json.dumps(report, indent=2, default=str)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
