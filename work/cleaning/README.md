# Retail data normalization

`normalize.py` exports `normalize_retail_data(data, source_name=None)`, returning
`(dataframe, report)`, and `generate_synthetic_sample(n_rows=240, seed=42)`.
Input may be a pandas DataFrame, a CSV/XLSX path, or a file-like upload. CSV
works with pandas alone; XLSX requires `openpyxl`.

## Accepted fields

The normalizer maps common retail headers, including UCI Online Retail names:
`InvoiceNo` → `invoice_id`, `StockCode` → `product_id`, `Description`,
`Quantity`, `UnitPrice`, `InvoiceDate`, `CustomerID`, and `Country`. It also
accepts common spellings such as `invoice`, `sku`, `qty`, `price`, `date`,
`customer_id`, and `region`. The unified output follows `MVP_CONTRACT.md`.

## Validation behavior

Invoice, product, quantity, unit price, and transaction date are required.
Rows with any missing/unparseable required value are dropped and counted in the
report. Quantity and price are numeric-coerced; dates are parsed as UTC. Blank
optional description/customer/country values remain null. Duplicate line items
are retained (multiple identical lines can be valid source records) and counted
for review. Source row numbers are 1-based spreadsheet row positions including
the header. `line_revenue` is the signed quantity × unit price calculation;
this is a revenue proxy, not profit. Negative quantity or a cancellation-style
invoice ID beginning with `C` marks `is_return`.

The synthetic fixture is generated from a fixed seed and is explicitly synthetic.
It is not observed business data and contains no anomaly or outcome labels.
