"""Normalize retail line-item uploads into the ProfitGuard unified schema.

Pandas is the only required dependency. Excel uploads additionally need openpyxl.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import io
import re

import pandas as pd


ALIASES = {
    "invoice_id": ["invoice_id", "invoice", "invoiceno", "invoice no", "invoice number", "order_id", "order number"],
    "product_id": ["product_id", "product", "stockcode", "stock code", "item_id", "sku"],
    "description": ["description", "product_description", "item description", "product name"],
    "quantity": ["quantity", "qty", "units"],
    "unit_price": ["unit_price", "unitprice", "price", "unit price", "selling price"],
    "transaction_at": ["transaction_at", "invoicedate", "invoice date", "date", "timestamp", "transaction date", "order date"],
    "customer_id": ["customer_id", "customerid", "customer id", "client_id"],
    "country": ["country", "region", "market"],
}
REQUIRED = ("invoice_id", "product_id", "quantity", "unit_price", "transaction_at")
OUTPUT_COLUMNS = ["invoice_id", "product_id", "description", "quantity", "unit_price",
                  "transaction_at", "customer_id", "country", "line_revenue", "is_return", "source_row"]


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())


def _load(data: Any, source_name: str | None) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        return data.copy()
    name = source_name or getattr(data, "name", "") or ""
    suffix = Path(str(name)).suffix.lower()
    if isinstance(data, (bytes, bytearray)):
        data = io.BytesIO(data)
    elif isinstance(data, str) and Path(data).exists():
        suffix = Path(data).suffix.lower()
    if suffix in (".xlsx", ".xls"):
        return pd.read_excel(data)
    # CSV is the default for extensionless uploaded streams.
    return pd.read_csv(data)


def normalize_retail_data(data: Any, source_name: str | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return normalized records and a validation report.

    Required-field rows that cannot be parsed are dropped. Optional text fields
    remain null. Exact duplicates are retained because repeated line items can
    be legitimate; their count is reported for review.
    """
    raw = _load(data, source_name)
    original_count = len(raw)
    raw.columns = [str(c).strip() for c in raw.columns]
    keys = {_key(c): c for c in raw.columns}
    mapped: dict[str, str] = {}
    missing = []
    for target, names in ALIASES.items():
        found = next((keys[_key(alias)] for alias in names if _key(alias) in keys), None)
        if found is not None:
            mapped[target] = found
        elif target in REQUIRED:
            missing.append(target)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing) + ". Required: invoice, product, quantity, unit price, and transaction date.")

    out = pd.DataFrame(index=raw.index)
    for col in OUTPUT_COLUMNS:
        if col in mapped:
            out[col] = raw[mapped[col]]
        else:
            out[col] = pd.NA
    # Preserve spreadsheet row locations (header is row 1); for dataframe input
    # this is a stable 1-based data-row ordinal.
    out["source_row"] = range(2, original_count + 2)
    for col in ("invoice_id", "product_id", "description", "customer_id", "country"):
        out[col] = out[col].astype("string").str.strip()
        out[col] = out[col].replace("", pd.NA)
    out["quantity"] = pd.to_numeric(out["quantity"], errors="coerce")
    out["unit_price"] = pd.to_numeric(out["unit_price"], errors="coerce")
    # UCI timestamps are day-first, while uploaded ISO dates are year-first.
    # Parse the two shapes separately: applying dayfirst=True to an entire
    # column can silently discard valid ISO dates such as 2024-01-30.
    date_input = out["transaction_at"]
    if pd.api.types.is_datetime64_any_dtype(date_input.dtype):
        parsed_dates = pd.to_datetime(date_input, errors="coerce", utc=True)
    else:
        date_values = date_input.astype("string").str.strip()
        iso_mask = date_values.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}", na=False)
        parsed_dates = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns, UTC]")
        parsed_dates.loc[iso_mask] = pd.to_datetime(date_values.loc[iso_mask], errors="coerce", utc=True)
        parsed_dates.loc[~iso_mask] = pd.to_datetime(date_values.loc[~iso_mask], errors="coerce", dayfirst=True, utc=True)
    out["transaction_at"] = parsed_dates
    required_valid = out[list(REQUIRED)].notna().all(axis=1)
    valid_count = int(required_valid.sum())
    dropped = int(original_count - valid_count)
    out = out.loc[required_valid].copy()
    out["line_revenue"] = out["quantity"] * out["unit_price"]
    cancellation = out["invoice_id"].str.upper().str.startswith("C", na=False)
    out["is_return"] = out["quantity"].lt(0) | cancellation
    out["source_row"] = out["source_row"].astype("int64")
    out = out[OUTPUT_COLUMNS].reset_index(drop=True)
    report = {
        "input_rows": original_count,
        "valid_rows": valid_count,
        "dropped_rows": dropped,
        "exact_duplicate_rows_retained": int(out.duplicated(subset=OUTPUT_COLUMNS[:-1], keep="first").sum()),
        "null_optional_fields": {c: int(out[c].isna().sum()) for c in ("description", "customer_id", "country")},
        "mapped_columns": mapped,
        "notes": ["Missing or unparseable required values are dropped.", "Optional description, customer_id, and country values may be null.", "Exact duplicate line items are retained and reported.", "Negative quantities and invoice IDs beginning with C are marked as returns."],
    }
    return out, report


def generate_synthetic_sample(n_rows: int = 240, seed: int = 42) -> pd.DataFrame:
    """Create a deterministic, explicitly synthetic fixture (not real labels)."""
    if n_rows < 1:
        raise ValueError("n_rows must be positive")
    rows = []
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    for i in range(n_rows):
        day = i // 8
        rows.append({
            "invoice_id": f"SYN-{i // 3 + 1:05d}",
            "product_id": f"SKU-{i % 12 + 1:03d}",
            "description": f"Synthetic item {i % 12 + 1:02d}",
            "quantity": 1 + ((i * 7 + seed) % 5),
            "unit_price": round(4.5 + ((i * 11 + seed) % 40) / 4, 2),
            "transaction_at": (start + timedelta(days=day, hours=(i % 8) * 2)).isoformat(),
            "customer_id": f"SYN-C{(i * 13) % 37 + 1:03d}",
            "country": "SYNTHETIC",
        })
    frame, _ = normalize_retail_data(pd.DataFrame(rows))
    frame.attrs["data_origin"] = "Synthetic fixture generated deterministically; not observed business data and contains no ground-truth anomaly labels."
    return frame
