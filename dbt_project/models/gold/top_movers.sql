/*
    top_movers.sql — Gold Layer

    Identifies the top 10 gainers and top 10 losers each day
    by 24-hour price change percentage.
*/

WITH prices AS (
    SELECT * FROM {{ ref('stg_crypto_prices') }}
),

ranked_gainers AS (
    SELECT
        extracted_date      AS report_date,
        coin_id,
        symbol,
        coin_name,
        current_price_usd,
        price_change_pct_24h,
        market_cap_usd,
        ROW_NUMBER() OVER (
            PARTITION BY extracted_date
            ORDER BY price_change_pct_24h DESC
        ) AS mover_rank,
        'gainer' AS mover_category
    FROM prices
    WHERE price_change_pct_24h IS NOT NULL
),

ranked_losers AS (
    SELECT
        extracted_date      AS report_date,
        coin_id,
        symbol,
        coin_name,
        current_price_usd,
        price_change_pct_24h,
        market_cap_usd,
        ROW_NUMBER() OVER (
            PARTITION BY extracted_date
            ORDER BY price_change_pct_24h ASC
        ) AS mover_rank,
        'loser' AS mover_category
    FROM prices
    WHERE price_change_pct_24h IS NOT NULL
),

combined AS (
    SELECT * FROM ranked_gainers WHERE mover_rank <= 10
    UNION ALL
    SELECT * FROM ranked_losers  WHERE mover_rank <= 10
)

SELECT * FROM combined
ORDER BY report_date DESC, mover_category, mover_rank
