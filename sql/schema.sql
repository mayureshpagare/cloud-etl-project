-- ============================================================================
-- schema.sql — DDL for the ETL Pipeline Medallion Architecture
-- Target: MotherDuck (Cloud DuckDB)
-- ============================================================================

-- ╔══════════════════════════════════════════════════════════════════════════╗
-- ║  BRONZE LAYER — raw ingested data, minimal transformation              ║
-- ╚══════════════════════════════════════════════════════════════════════════╝

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.markets (
    -- CoinGecko identifiers
    id                                   VARCHAR     NOT NULL,
    symbol                               VARCHAR,
    name                                 VARCHAR,
    image                                VARCHAR,

    -- Price & market data
    current_price                        DOUBLE,
    market_cap                           BIGINT,
    market_cap_rank                      INTEGER,
    fully_diluted_valuation              BIGINT,
    total_volume                         BIGINT,
    high_24h                             DOUBLE,
    low_24h                              DOUBLE,

    -- Price changes
    price_change_24h                     DOUBLE,
    price_change_percentage_24h          DOUBLE,
    market_cap_change_24h                BIGINT,
    market_cap_change_percentage_24h     DOUBLE,

    -- Supply metrics
    circulating_supply                   DOUBLE,
    total_supply                         DOUBLE,
    max_supply                           DOUBLE,

    -- All-time high / low
    ath                                  DOUBLE,
    ath_change_percentage                DOUBLE,
    ath_date                             VARCHAR,
    atl                                  DOUBLE,
    atl_change_percentage                DOUBLE,
    atl_date                             VARCHAR,

    -- Timestamps
    last_updated                         VARCHAR,

    -- Extended price changes (1h, 24h, 7d)
    price_change_percentage_1h_in_currency   DOUBLE,
    price_change_percentage_24h_in_currency  DOUBLE,
    price_change_percentage_7d_in_currency   DOUBLE,

    -- ROI (flattened from nested JSON)
    roi_times                            DOUBLE,
    roi_currency                         VARCHAR,
    roi_percentage                       DOUBLE,

    -- Pipeline metadata
    _extracted_at                         VARCHAR     NOT NULL,
    _extracted_date                       VARCHAR     NOT NULL,
    _source                              VARCHAR     NOT NULL
);


-- ╔══════════════════════════════════════════════════════════════════════════╗
-- ║  SILVER LAYER — cleaned, typed, deduplicated                           ║
-- ║  (managed by dbt — DDL here for reference only)                        ║
-- ╚══════════════════════════════════════════════════════════════════════════╝

CREATE SCHEMA IF NOT EXISTS staging;

-- This table is materialized by dbt model: stg_crypto_prices
-- Included here as reference DDL.
CREATE TABLE IF NOT EXISTS staging.stg_crypto_prices (
    coin_id                     VARCHAR     NOT NULL,
    symbol                      VARCHAR     NOT NULL,
    coin_name                   VARCHAR     NOT NULL,
    current_price_usd           DOUBLE,
    market_cap_usd              BIGINT,
    market_cap_rank             INTEGER,
    total_volume_usd            BIGINT,
    high_24h_usd                DOUBLE,
    low_24h_usd                 DOUBLE,
    price_change_pct_1h         DOUBLE,
    price_change_pct_24h        DOUBLE,
    price_change_pct_7d         DOUBLE,
    circulating_supply          DOUBLE,
    total_supply                DOUBLE,
    max_supply                  DOUBLE,
    ath_usd                     DOUBLE,
    ath_change_pct              DOUBLE,
    ath_date                    TIMESTAMP,
    atl_usd                     DOUBLE,
    atl_change_pct              DOUBLE,
    atl_date                    TIMESTAMP,
    last_updated_at             TIMESTAMP,
    extracted_date              DATE        NOT NULL,
    extracted_at                TIMESTAMP   NOT NULL
);


-- ╔══════════════════════════════════════════════════════════════════════════╗
-- ║  GOLD LAYER — aggregated business metrics                              ║
-- ║  (managed by dbt — DDL here for reference only)                        ║
-- ╚══════════════════════════════════════════════════════════════════════════╝

CREATE SCHEMA IF NOT EXISTS analytics;

-- Daily market summary
CREATE TABLE IF NOT EXISTS analytics.daily_market_summary (
    report_date                 DATE        NOT NULL,
    total_coins                 INTEGER,
    total_market_cap_usd        BIGINT,
    total_volume_usd            BIGINT,
    avg_price_change_pct_24h    DOUBLE,
    median_price_change_pct_24h DOUBLE,
    max_price_change_pct_24h    DOUBLE,
    min_price_change_pct_24h    DOUBLE,
    top_coin_by_market_cap      VARCHAR,
    top_coin_price_usd          DOUBLE
);

-- Daily top movers (gainers & losers)
CREATE TABLE IF NOT EXISTS analytics.top_movers (
    report_date                 DATE        NOT NULL,
    coin_id                     VARCHAR     NOT NULL,
    symbol                      VARCHAR,
    coin_name                   VARCHAR,
    current_price_usd           DOUBLE,
    price_change_pct_24h        DOUBLE,
    market_cap_usd              BIGINT,
    mover_rank                  INTEGER,
    mover_category              VARCHAR     -- 'gainer' or 'loser'
);
