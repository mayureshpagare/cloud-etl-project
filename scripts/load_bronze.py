#!/usr/bin/env python3
"""
load_bronze.py — Load bronze Parquet into MotherDuck (Cloud DuckDB).

Reads today's markets Parquet file and upserts it into the `raw.markets`
table in MotherDuck.  Idempotent — re-running for the same date replaces
existing rows via DELETE + INSERT within a transaction.
"""

import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"

DATABASE_NAME = "etl_pipeline"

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
# Schema bootstrap
# ---------------------------------------------------------------------------

CREATE_SCHEMA_SQL = "CREATE SCHEMA IF NOT EXISTS raw;"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS raw.markets (
    id                                   VARCHAR,
    symbol                               VARCHAR,
    name                                 VARCHAR,
    image                                VARCHAR,
    current_price                        DOUBLE,
    market_cap                           BIGINT,
    market_cap_rank                      INTEGER,
    fully_diluted_valuation              BIGINT,
    total_volume                         BIGINT,
    high_24h                             DOUBLE,
    low_24h                              DOUBLE,
    price_change_24h                     DOUBLE,
    price_change_percentage_24h          DOUBLE,
    market_cap_change_24h                BIGINT,
    market_cap_change_percentage_24h     DOUBLE,
    circulating_supply                   DOUBLE,
    total_supply                         DOUBLE,
    max_supply                           DOUBLE,
    ath                                  DOUBLE,
    ath_change_percentage                DOUBLE,
    ath_date                             VARCHAR,
    atl                                  DOUBLE,
    atl_change_percentage                DOUBLE,
    atl_date                             VARCHAR,
    last_updated                         VARCHAR,
    price_change_percentage_1h_in_currency   DOUBLE,
    price_change_percentage_24h_in_currency  DOUBLE,
    price_change_percentage_7d_in_currency   DOUBLE,
    roi_times                            DOUBLE,
    roi_currency                         VARCHAR,
    roi_percentage                       DOUBLE,
    _extracted_at                         VARCHAR,
    _extracted_date                       VARCHAR,
    _source                              VARCHAR
);
"""

# ---------------------------------------------------------------------------
# Load logic
# ---------------------------------------------------------------------------


def get_motherduck_connection() -> duckdb.DuckDBPyConnection:
    """
    Open a persistent connection to MotherDuck.

    Requires MOTHERDUCK_TOKEN environment variable.
    """
    token = os.getenv("MOTHERDUCK_TOKEN")
    if not token:
        raise EnvironmentError(
            "MOTHERDUCK_TOKEN is not set. "
            "Get your free token at https://app.motherduck.com"
        )

    conn_str = f"md:{DATABASE_NAME}?motherduck_token={token}"
    logger.info("Connecting to MotherDuck database '%s' …", DATABASE_NAME)
    conn = duckdb.connect(conn_str)
    logger.info("Connected successfully.")
    return conn


def bootstrap_schema(conn: duckdb.DuckDBPyConnection) -> None:
    """Create schema and table if they don't exist."""
    conn.execute(CREATE_SCHEMA_SQL)
    conn.execute(CREATE_TABLE_SQL)
    logger.info("Schema bootstrap complete (raw.markets).")


def load_parquet(conn: duckdb.DuckDBPyConnection, parquet_path: Path, run_date: str) -> int:
    """
    Idempotent load: delete any existing rows for this date, then insert.

    Uses a transaction so partial failures leave no orphaned state.
    """
    logger.info("Loading %s into raw.markets …", parquet_path.name)

    # Use a transaction for atomicity
    conn.execute("BEGIN TRANSACTION;")
    try:
        # Delete existing data for this run_date (idempotency)
        delete_count = conn.execute(
            "DELETE FROM raw.markets WHERE _extracted_date = ?;", [run_date]
        ).fetchone()
        logger.info("Deleted %s existing row(s) for date %s.", delete_count[0] if delete_count else 0, run_date)

        # Insert new data from Parquet
        conn.execute(
            f"""
            INSERT INTO raw.markets
            SELECT * FROM read_parquet('{parquet_path.as_posix()}');
            """
        )
        row_count = conn.execute(
            "SELECT COUNT(*) FROM raw.markets WHERE _extracted_date = ?;",
            [run_date],
        ).fetchone()[0]

        conn.execute("COMMIT;")
        logger.info("Inserted %d row(s) for date %s.", row_count, run_date)
        return row_count

    except Exception:
        conn.execute("ROLLBACK;")
        logger.exception("Load failed — transaction rolled back.")
        raise


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    run_date = os.getenv(
        "RUN_DATE", datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )
    parquet_path = BRONZE_DIR / f"markets_{run_date}.parquet"

    if not parquet_path.exists():
        logger.error("Bronze file not found: %s", parquet_path)
        logger.error("Run extract.py first.")
        sys.exit(1)

    logger.info("═══ Bronze load started for %s ═══", run_date)

    conn = get_motherduck_connection()
    try:
        bootstrap_schema(conn)
        row_count = load_parquet(conn, parquet_path, run_date)
        logger.info("═══ Bronze load complete — %d rows loaded ═══", row_count)
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.exception("Fatal error during bronze load.")
        sys.exit(1)
