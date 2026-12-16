"""Reusable daily and product-level visualizations for normalized retail rows.

All money fields are selling-price revenue proxies. This source has no costs or
margins, so this module never labels an amount as profit.
"""
from __future__ import annotations

import pandas as pd


def daily_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Aggregate normalized rows by UTC calendar day.

    Returns `day`, `gross_sales_proxy`, `return_value_proxy`, `net_sales_proxy`,
    `units_sold`, and `return_units`. Return/cancellation lines are separated
    using normalized `is_return`; no refund or margin accounting is inferred.
    """
    columns = ["day", "gross_sales_proxy", "return_value_proxy",
               "net_sales_proxy", "units_sold", "return_units"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    required = {"transaction_at", "quantity", "line_revenue", "is_return"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError("Missing normalized columns: " + ", ".join(sorted(missing)))

    rows = frame.copy()
    rows["day"] = pd.to_datetime(rows["transaction_at"], errors="coerce", utc=True).dt.floor("D")
    rows["quantity"] = pd.to_numeric(rows["quantity"], errors="coerce").fillna(0)
    rows["line_revenue"] = pd.to_numeric(rows["line_revenue"], errors="coerce").fillna(0)
    returned = rows["is_return"].fillna(False).astype(bool)
    rows["gross_sales_proxy"] = rows["line_revenue"].where(~returned & rows["line_revenue"].gt(0), 0)
    rows["return_value_proxy"] = rows["line_revenue"].abs().where(returned, 0)
    rows["net_sales_proxy"] = rows["gross_sales_proxy"] - rows["return_value_proxy"]
    rows["units_sold"] = rows["quantity"].clip(lower=0).where(~returned, 0)
    rows["return_units"] = rows["quantity"].abs().where(returned, 0)
    result = rows.dropna(subset=["day"]).groupby("day", as_index=False)[columns[1:]].sum()
    return result[columns].sort_values("day").reset_index(drop=True)


def product_ranking(frame: pd.DataFrame) -> pd.DataFrame:
    """Rank products by gross sales proxy and sold units; include return proxy."""
    columns = ["product_id", "description", "gross_sales_proxy", "units_sold", "return_value_proxy"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    required = {"product_id", "quantity", "line_revenue", "is_return"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError("Missing normalized columns: " + ", ".join(sorted(missing)))
    rows = frame.copy()
    rows["quantity"] = pd.to_numeric(rows["quantity"], errors="coerce").fillna(0)
    rows["line_revenue"] = pd.to_numeric(rows["line_revenue"], errors="coerce").fillna(0)
    returned = rows["is_return"].fillna(False).astype(bool)
    rows["gross_sales_proxy"] = rows["line_revenue"].where(~returned & rows["line_revenue"].gt(0), 0)
    rows["return_value_proxy"] = rows["line_revenue"].abs().where(returned, 0)
    rows["units_sold"] = rows["quantity"].clip(lower=0).where(~returned, 0)
    if "description" not in rows:
        rows["description"] = pd.NA
    result = rows.groupby("product_id", dropna=False, as_index=False).agg(
        description=("description", "first"),
        gross_sales_proxy=("gross_sales_proxy", "sum"),
        units_sold=("units_sold", "sum"),
        return_value_proxy=("return_value_proxy", "sum"),
    )
    return result[columns].sort_values(["gross_sales_proxy", "units_sold"], ascending=False).reset_index(drop=True)


