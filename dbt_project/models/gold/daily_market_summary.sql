/*
    daily_market_summary.sql — Gold Layer

    Aggregates the silver crypto prices into a single daily snapshot
    of the overall cryptocurrency market.
*/

WITH prices AS (
    SELECT * FROM {{ ref('stg_crypto_prices') }}
),

daily_agg AS (
    SELECT
        extracted_date                                          AS report_date,

        -- Counts
        COUNT(DISTINCT coin_id)                                 AS total_coins,

        -- Market totals
        SUM(market_cap_usd)                                     AS total_market_cap_usd,
        SUM(total_volume_usd)                                   AS total_volume_usd,

        -- Price change distribution (24h)
        ROUND(AVG(price_change_pct_24h), 4)                     AS avg_price_change_pct_24h,
        ROUND(MEDIAN(price_change_pct_24h), 4)                  AS median_price_change_pct_24h,
        ROUND(MAX(price_change_pct_24h), 4)                     AS max_price_change_pct_24h,
        ROUND(MIN(price_change_pct_24h), 4)                     AS min_price_change_pct_24h,

        -- Top coin snapshot
        FIRST(coin_name ORDER BY market_cap_rank ASC)           AS top_coin_by_market_cap,
        FIRST(current_price_usd ORDER BY market_cap_rank ASC)   AS top_coin_price_usd

    FROM prices
    GROUP BY extracted_date
)

SELECT * FROM daily_agg
ORDER BY report_date DESC
