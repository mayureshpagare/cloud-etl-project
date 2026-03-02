#!/usr/bin/env python3
"""
extract.py — Bronze Layer: Extract cryptocurrency market data from CoinGecko.

Calls the CoinGecko free API for top-100 coins by market cap,
applies retry/backoff logic, and writes raw data as Parquet
into data/bronze/markets_YYYY-MM-DD.parquet.
"""

import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

COINGECKO_BASE_URL = "https://api.coingecko.com/api/v3"
MARKETS_ENDPOINT = f"{COINGECKO_BASE_URL}/coins/markets"

# CoinGecko free tier: ~10-30 requests/min.  We fetch 250 coins in 1 call.
REQUEST_PARAMS = {
    "vs_currency": "usd",
    "order": "market_cap_desc",
    "per_page": 250,
    "page": 1,
    "sparkline": "false",
    "price_change_percentage": "1h,24h,7d",
}

MAX_RETRIES = 5
INITIAL_BACKOFF_SECONDS = 2  # doubles each retry (exponential backoff)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Extraction helpers
# ---------------------------------------------------------------------------


def fetch_markets(session: requests.Session) -> list[dict]:
    """
    Fetch market data from CoinGecko with exponential backoff.

    Returns the parsed JSON list on success; raises on exhausted retries.
    """
    backoff = INITIAL_BACKOFF_SECONDS

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.info("API request attempt %d/%d …", attempt, MAX_RETRIES)
            response = session.get(
                MARKETS_ENDPOINT,
                params=REQUEST_PARAMS,
                timeout=30,
            )

            # Rate-limit hit → back off and retry
            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", backoff))
                logger.warning(
                    "Rate-limited (429). Retrying in %d s …", retry_after
                )
                time.sleep(retry_after)
                backoff *= 2
                continue

            response.raise_for_status()
            data = response.json()
            logger.info("Received %d records from CoinGecko.", len(data))
            return data

        except requests.exceptions.RequestException as exc:
            logger.error("Request failed: %s", exc)
            if attempt == MAX_RETRIES:
                raise
            logger.info("Retrying in %d s …", backoff)
            time.sleep(backoff)
            backoff *= 2

    # Should never reach here, but just in case
    raise RuntimeError("All retry attempts exhausted.")


def save_bronze_parquet(records: list[dict], run_date: str) -> Path:
    """
    Convert raw API records to a DataFrame, stamp metadata, and save as
    Parquet in the bronze directory.

    Returns the path to the written file.
    """
    df = pd.DataFrame(records)

    # ----- Metadata columns for lineage & idempotency -----
    df["_extracted_at"] = datetime.now(timezone.utc).isoformat()
    df["_extracted_date"] = run_date
    df["_source"] = "coingecko_markets_v3"

    # Flatten nested 'roi' dict → separate columns (or null)
    if "roi" in df.columns:
        roi_df = pd.json_normalize(df["roi"].apply(lambda x: x if isinstance(x, dict) else {}))
        roi_df.columns = [f"roi_{c}" for c in roi_df.columns]
        df = pd.concat([df.drop(columns=["roi"]), roi_df], axis=1)

    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BRONZE_DIR / f"markets_{run_date}.parquet"
    df.to_parquet(out_path, engine="pyarrow", index=False)
    logger.info("Bronze Parquet written → %s  (%d rows)", out_path, len(df))
    return out_path


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    run_date = os.getenv("RUN_DATE", datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    logger.info("═══ Bronze extraction started for %s ═══", run_date)

    session = requests.Session()
    session.headers.update({"Accept": "application/json"})

    # Optional: if user has a CoinGecko Demo API key, use it for higher limits
    api_key = os.getenv("COINGECKO_API_KEY")
    if api_key:
        session.headers.update({"x-cg-demo-api-key": api_key})
        logger.info("Using CoinGecko Demo API key for elevated rate limits.")

    records = fetch_markets(session)
    out_path = save_bronze_parquet(records, run_date)
    logger.info("═══ Bronze extraction complete → %s ═══", out_path.name)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.exception("Fatal error during extraction.")
        sys.exit(1)
