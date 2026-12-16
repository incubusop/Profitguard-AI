#!/usr/bin/env python3
"""Fetch the official UCI Online Retail II archive and record provenance.

Usage: python work/data/download_uci_online_retail_ii.py
Output: work/data/raw/online_retail_ii.zip and the extracted workbook.
Raw data are intentionally kept out of version control.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "raw"
ZIP_PATH = RAW_DIR / "online_retail_ii.zip"
DATA_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
SOURCE_PAGE = "https://archive.ics.uci.edu/dataset/502/online+retail+ii"
DOI = "https://doi.org/10.24432/C5CG6D"
EXPECTED_XLSX = "online_retail_II.xlsx"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch_archive() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if ZIP_PATH.exists() and ZIP_PATH.stat().st_size > 0:
        print(f"Using existing archive: {ZIP_PATH}")
        return
    ZIP_PATH.unlink(missing_ok=True)
    request = urllib.request.Request(DATA_URL, headers={"User-Agent": "ProfitGuardAI-MVP/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, ZIP_PATH.open("wb") as out:
            total = int(response.headers.get("Content-Length", "0"))
            downloaded = 0
            while True:
                block = response.read(1024 * 1024)
                if not block:
                    break
                out.write(block)
                downloaded += len(block)
                if total:
                    print(f"\rDownloaded {downloaded:,}/{total:,} bytes", end="", flush=True)
        print()
    except Exception:
        ZIP_PATH.unlink(missing_ok=True)
        raise


def main() -> int:
    try:
        fetch_archive()
        with zipfile.ZipFile(ZIP_PATH) as archive:
            names = archive.namelist()
            candidates = [name for name in names if Path(name).name.lower() == EXPECTED_XLSX.lower()]
            if not candidates:
                raise RuntimeError(f"Expected {EXPECTED_XLSX} in UCI ZIP; found: {names}")
            # Extract only the expected workbook; never trust archive paths.
            member = candidates[0]
            workbook = RAW_DIR / EXPECTED_XLSX
            with archive.open(member) as source, workbook.open("wb") as target:
                while block := source.read(1024 * 1024):
                    target.write(block)
        metadata = {
            "dataset": "Online Retail II",
            "publisher": "UCI Machine Learning Repository",
            "creator": "Daqing Chen",
            "year": 2012,
            "uci_dataset_id": 502,
            "source_page": SOURCE_PAGE,
            "download_url": DATA_URL,
            "doi": DOI,
            "license": "CC BY 4.0",
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "archive_file": ZIP_PATH.name,
            "archive_bytes": ZIP_PATH.stat().st_size,
            "archive_sha256": sha256(ZIP_PATH),
            "workbook_file": workbook.name,
            "workbook_bytes": workbook.stat().st_size,
            "workbook_sha256": sha256(workbook),
            "archive_member": member,
            "note": "Checksums identify the exact downloaded files; UCI may update its hosted archive.",
        }
        metadata_path = RAW_DIR / "metadata.json"
        metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        print(f"Workbook: {workbook}\nMetadata: {metadata_path}")
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        print(f"Dataset acquisition failed: {exc}", file=sys.stderr)
        print("See DATA_PROVENANCE.md for the manual download fallback.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

