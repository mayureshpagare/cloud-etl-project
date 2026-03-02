# 🚀 Crypto Market ETL Pipeline

A production-grade, fully automated ETL pipeline that extracts daily cryptocurrency market data from [CoinGecko](https://www.coingecko.com/), transforms it through a **Medallion Architecture** (Bronze → Silver → Gold), and loads it into [MotherDuck](https://motherduck.com/) (Cloud DuckDB) — all running on **free-forever** services.

---

## 📐 Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────────────────┐
│  CoinGecko  │────▶│  extract.py  │────▶│  Bronze (raw Parquet)     │
│  Free API   │     │  (Python)    │     │  MotherDuck: raw.markets  │
└─────────────┘     └──────────────┘     └────────────┬──────────────┘
                                                      │  dbt run
                                                      ▼
                                         ┌───────────────────────────┐
                                         │  Silver (cleaned)         │
                                         │  staging.stg_crypto_prices│
                                         └────────────┬──────────────┘
                                                      │  dbt run
                                                      ▼
                                         ┌───────────────────────────┐
                                         │  Gold (aggregated)        │
                                         │  analytics.*              │
                                         └───────────────────────────┘

           Orchestrated by GitHub Actions (daily cron @ 06:00 UTC)
```

### Medallion Layers

| Layer | Schema | Description |
|-------|--------|-------------|
| **Bronze** | `raw` | Raw API response stored as Parquet, loaded into `raw.markets` |
| **Silver** | `staging` | Cleaned, deduplicated, typed → `staging.stg_crypto_prices` |
| **Gold** | `analytics` | Business metrics → `analytics.daily_market_summary`, `analytics.top_movers` |

---

## 📂 Project Structure

```
pipeline-project/
├── .github/
│   └── workflows/
│       └── etl_pipeline.yml        # Scheduled GitHub Actions workflow
├── scripts/
│   ├── extract.py                  # Bronze: CoinGecko API → Parquet
│   └── load_bronze.py              # Bronze: Parquet → MotherDuck
├── dbt_project/
│   ├── dbt_project.yml             # dbt configuration
│   ├── profiles.yml                # MotherDuck connection profile
│   └── models/
│       ├── sources.yml             # Source definition (raw.markets)
│       ├── silver/
│       │   ├── stg_crypto_prices.sql   # Cleaned + typed data
│       │   └── schema.yml
│       └── gold/
│           ├── daily_market_summary.sql  # Market aggregates
│           ├── top_movers.sql            # Top gainers & losers
│           └── schema.yml
├── sql/
│   └── schema.sql                  # Reference DDL for all layers
├── data/
│   └── bronze/                     # Local Parquet output (gitignored)
├── requirements.txt
├── .gitignore
└── README.md                       # ← You are here
```

---

## 🛠️ Setup Guide

### Prerequisites

- Python 3.11+
- A free [MotherDuck](https://app.motherduck.com) account
- A GitHub repository with Actions enabled

### 1. Get Your MotherDuck Token

1. Sign up at [app.motherduck.com](https://app.motherduck.com) (free, no credit card).
2. Go to **Settings → Service Tokens**.
3. Click **Create Token** and copy the value.

### 2. Configure GitHub Secrets

In your GitHub repo, go to **Settings → Secrets and variables → Actions** and add:

| Secret Name | Value |
|-------------|-------|
| `MOTHERDUCK_TOKEN` | Your MotherDuck service token |

> **Optional:** If you have a CoinGecko Demo API key for higher rate limits, add `COINGECKO_API_KEY` as well. The pipeline works without it using the free public endpoint.

### 3. Push & Trigger

```bash
git add .
git commit -m "feat: initial ETL pipeline"
git push origin main
```

The pipeline will run automatically at **06:00 UTC daily**, or you can trigger it manually:

1. Go to **Actions → "ETL Pipeline — Crypto Market Data"**
2. Click **Run workflow**
3. Optionally enter a specific date (e.g. `2026-03-01`)

---

## 💻 Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run extraction (saves Parquet locally)
python scripts/extract.py

# Load into MotherDuck (requires token)
export MOTHERDUCK_TOKEN="your_token_here"
python scripts/load_bronze.py

# Run dbt transformations
cd dbt_project
dbt run --profiles-dir .
dbt test --profiles-dir .
```

For local development **without** MotherDuck:

```bash
cd dbt_project
dbt run --profiles-dir . --target dev   # Uses local dev.duckdb file
```

---

## 📊 Gold Layer Outputs

### `analytics.daily_market_summary`

Daily market snapshot with:
- Total market cap & volume
- Average / median / max / min 24h price change %
- Top coin by market cap and its price

### `analytics.top_movers`

Daily top 10 gainers and top 10 losers by 24h price change percentage with price, market cap, and ranking.

---

## 🔑 Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Parquet for bronze** | ~10× smaller than JSON, columnar compression, built-in types |
| **Idempotent loads** | DELETE + INSERT in a transaction — safe to re-run for any date |
| **dbt for transforms** | SQL-based, testable, self-documenting lineage |
| **MotherDuck** | Cloud DuckDB with free tier (10 GB), zero server management |
| **No API key needed** | CoinGecko free endpoint works without auth (optional key for higher limits) |

---

## 💰 Cost: $0.00

| Service | Tier | Limit |
|---------|------|-------|
| CoinGecko API | Free | 10-30 req/min |
| GitHub Actions | Free | 2,000 min/month |
| MotherDuck | Free | 10 GB storage |
| dbt-core | Open Source | Unlimited |

---

## License

MIT
