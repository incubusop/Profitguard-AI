# Dataset provenance and acquisition

## Selected source

The demonstration dataset is **Online Retail II**, published by the UCI Machine Learning Repository and created by Daqing Chen. It contains 1,067,371 transaction rows covering 1 December 2009 through 9 December 2011 for a UK-based registered non-store retailer. The source workbook has two sheets and eight original fields: InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, and Country.

- Official UCI record: <https://archive.ics.uci.edu/dataset/502/online+retail+ii>
- DOI: <https://doi.org/10.24432/C5CG6D>
- License stated by UCI: **CC BY 4.0** (<https://creativecommons.org/licenses/by/4.0/>). Attribute the source and retain this notice when redistributing adapted data.
- Suggested citation: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D

## Reproducible download

From the repository root, run:

```sh
python work/data/download_uci_online_retail_ii.py
```

The script downloads UCI's dataset 502 ZIP, extracts only `online_retail_II.xlsx` to `work/data/raw/`, and writes `work/data/raw/metadata.json` with the UTC retrieval time, byte counts, archive member, source URLs, and SHA-256 checksums for both files. The script reuses an existing archive; delete the raw archive and workbook to fetch a fresh upstream copy. Raw data are not committed to the repository. Verify the metadata checksum if moving files between machines. UCI does not publish a stable checksum, so the recorded checksum fingerprints the retrieved copy and does not prove authenticity independently of the official HTTPS source.

The fetch endpoint used by the script is `https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip`. If it changes, use the official UCI record's Download control and save the ZIP as `work/data/raw/online_retail_ii.zip`; run the script again to validate/extract and generate metadata.

## Limits and interpretation

- This is historical data from one UK retailer, not representative validation for a current business, other markets, or other currencies.
- UCI describes transaction records, not audited accounting outcomes. There is no cost, margin, inventory-on-hand, or verified profit field. `Quantity × UnitPrice` is a deterministic signed line-revenue proxy only; do not describe it as profit.
- The source has missing customer identifiers and descriptions, cancellation invoice numbers (commonly prefixed `C`), negative quantities, and other data quality quirks. Preserve signed quantities and document cleaning rules; cancellations/returns are not ground-truth anomaly labels.
- No anomaly ground truth or future-demand target is provided. Any injected anomalies must be labeled as synthetic and any forecasts evaluated with time-based holdout.
- The workbook may contain customer identifiers. Keep it local, avoid publishing row-level data, and aggregate or redact identifiers in any shared outputs.
- Cleaning can change row counts and type representations. Preserve the unmodified workbook as the source asset and record cleaning rules separately.

## If download is unavailable

Use the official UCI record above and its Download control, subject to the same CC BY 4.0 attribution. Save the downloaded ZIP at `work/data/raw/online_retail_ii.zip` and run the acquisition script. If no network or UCI access is available, continue only with the repository's explicitly labeled synthetic fixture; do not represent synthetic rows as UCI records or claim model performance on real business data. Manual download instructions are preferable to silently substituting an unverified third-party mirror.
