/*
    stg_crypto_prices.sql — Silver Layer
    
    Cleans and standardizes raw CoinGecko market data:
    - Renames columns to business-friendly names
    - Casts string timestamps to proper TIMESTAMP type
    - Casts _extracted_date to DATE
    - Deduplicates by (coin_id, extracted_date), keeping the latest extraction
*/

WITH source AS (
    SELECT * FROM {{ source('raw', 'markets') }}
),

deduplicated AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY id, _extracted_date
            ORDER BY _extracted_at DESC
        ) AS _row_num
    FROM source
),

cleaned AS (
    SELECT
        -- Identifiers
        id                                          AS coin_id,
        UPPER(symbol)                               AS symbol,
        name                                        AS coin_name,

        -- Price & market data
        current_price                               AS current_price_usd,
        market_cap                                  AS market_cap_usd,
        market_cap_rank,
        total_volume                                AS total_volume_usd,
        high_24h                                    AS high_24h_usd,
        low_24h                                     AS low_24h_usd,

        -- Price change percentages
        COALESCE(price_change_percentage_1h_in_currency, 0)  AS price_change_pct_1h,
        COALESCE(price_change_percentage_24h, 0)             AS price_change_pct_24h,
        COALESCE(price_change_percentage_7d_in_currency, 0)  AS price_change_pct_7d,

        -- Supply
        circulating_supply,
        total_supply,
        max_supply,

        -- All-time high / low (cast ISO strings → timestamps)
        ath                                         AS ath_usd,
        ath_change_percentage                       AS ath_change_pct,
        TRY_CAST(ath_date AS TIMESTAMP)             AS ath_date,
        atl                                         AS atl_usd,
        atl_change_percentage                       AS atl_change_pct,
        TRY_CAST(atl_date AS TIMESTAMP)             AS atl_date,

        -- Metadata
        TRY_CAST(last_updated AS TIMESTAMP)         AS last_updated_at,
        CAST(_extracted_date AS DATE)               AS extracted_date,
        TRY_CAST(_extracted_at AS TIMESTAMP)        AS extracted_at

    FROM deduplicated
    WHERE _row_num = 1
)

SELECT * FROM cleaned
