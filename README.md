# MassKara Festival Google Trends Interest & MNL–BCD Travel Price Surge Tracker

An end-to-end data engineering and analytics project tracking whether spikes in Google Trends search interest for **"Masskara"** correlate with Manila-to-Bacolod (`MNL–BCD`) airfare and Bacolod hotel price surges ahead of the October MassKara Festival.

**Live dashboard:** [View the MassKara Travel Price Tracker](https://www.naehum-dela-cruz.dev/dep-data-engineering-naehum/)

---

## Problem

Travelers heading to Bacolod for the MassKara Festival may expect to face steep last-minute airfare and accommodation markups. This project investigates a possible indicator for these markups, namely:

> *Does an uptick in Google Trends Interest Over Time for "Masskara" correlate with—or precede—price surges in `MNL–BCD` flights and Bacolod hotels leading up to the festival?*

---

## Audience

- **Budget-Conscious Travelers:** Identify the booking lead-time window before airline fares escalate sharply.
- **Local Bacolod Businesses & Hospitality Vendors:** Distinguish casual search curiosity from sustained pre-festival demand signals.
- **Data Practitioners:** Reference a reproducible pipeline combining API ingestion, SQLite/CSV modeling, statistical analysis, and a static interactive dashboard.

---

## Data Source

Daily snapshots are collected via **SerpApi** (primary) with **Apify** actors as fallbacks, stored as append-only JSONL files in `data/raw/`:

| Dataset | Raw File | Primary Source | Fallback (Apify) | Coverage & Modes |
|---|---|---|---|---|
| **Flights (`MNL → BCD`)** | `data/raw/google_flights.jsonl` | SerpApi Google Flights | `johnvc/Google-Flights-Data-Scraper-Flight-and-Price-Search` | `festival_target` (Oct 9, 2026 arrival) & `rolling` (next-day baseline) |
| **Hotels (Bacolod)** | `data/raw/google_hotels.jsonl` | SerpApi Google Hotels | `kaix/google-hotels-scraper` | `festival_target` (Oct 9–13, 2026 stay) & `rolling` (1-night tomorrow) |
| **Google Trends (`Masskara`)** | `data/raw/google_trends.jsonl` | SerpApi Google Trends | `data_xplorer/google-trends-fast-scraper` | Daily Interest Over Time index (`0–100`) |

> **Why two collection modes?** `festival_target` tracks prices for the fixed October festival window as the date approaches, while `rolling` captures next-day baseline prices to separate festival-specific markups from general market drift.

---

## Pipeline

The pipeline transforms raw JSONL snapshots into cleaned tables, an analytical master dataset, a SQLite database, Path B KPI exports, and an interactive dashboard:

```text
data/raw/*.jsonl
   │
   ├─► scripts/transform.py
   │      ├── data/processed/cleaned_flights.csv
   │      ├── data/processed/cleaned_hotels.csv
   │      ├── data/processed/cleaned_trends.csv
   │      └── data/processed/masskara/analysis/master.csv  (83 daily rows, 31 columns)
   │
   ├─► scripts/run_sql_analysis.py
   │      └── data/masskara.db  (SQLite tables queried by scripts/queries.sql)
   │
   ├─► scripts/run_path_b_analysis.py
   │      ├── output/kpi_daily_metrics.csv
   │      ├── output/kpi_cohort_scorecard.csv
   │      ├── output/kpi_lag_correlation.csv
   │      └── output/segmentation_cohort_buzz_summary.csv
   │
   └─► scripts/build_dashboard.py
          └── dashboard/index.html  (self-contained Plotly dashboard)
```

### Repository Structure

```text
├── .github/workflows/       # Scheduled ingest, transform, and GitHub Pages deploy workflows
├── dashboard/               # Generated self-contained HTML dashboard (index.html)
├── data/
│   ├── raw/                 # Raw JSONL snapshots from SerpApi / Apify
│   ├── processed/           # Cleaned CSVs and analytical master.csv
│   └── masskara.db          # SQLite database refreshed by run_sql_analysis.py
├── notebooks/               # Select weekly notebooks (Weeks 8–19)
├── output/                  # Path B KPI/segmentation CSVs and EDA figures (output/figures/)
├── scripts/                 # Modular ingestion, transform, SQL, KPI, and dashboard scripts
└── requirements.txt         # Python dependencies
```

### Data Quality & Validation

`scripts/transform.py` enforces automated quality gates before writing `master.csv`:
- `date_collected` has zero nulls and is 100% unique in `master.csv`.
- `trend_search_score` is strictly bounded within `[0, 100]`.
- Observed festival and rolling prices are positive (`> 0`) when present.
- `collection_mode` only contains `festival_target` or `rolling`, and `days_to_festival >= 0`.
- Re-running `scripts/transform.py` on the same raw files is idempotent.

---

## Analysis

Analytical work is documented across `scripts/queries.sql`, `scripts/run_path_b_analysis.py`, and `notebooks/`:

- **SQL Exploration (`notebooks/week_8_sql.ipynb`, `scripts/queries.sql`):** Compares festival vs. rolling fares, tracks daily escalation, and breaks down festival airfares by carrier (Philippines AirAsia, Cebu Pacific, Philippine Airlines).
- **Profiling, Cleaning & EDA (`notebooks/week_9_pandas_profiling.ipynb` – `notebooks/week_16_insights.ipynb`):** Profiles raw schemas, engineers lag/velocity features, checks statistical inference, and produces 5 EDA figures under `output/figures/`.
- **Segmentation & KPIs (`notebooks/week_17_segmentation.ipynb` – `notebooks/week_19_stakeholder_brief.ipynb`):** Evaluates 36 pre-festival observation days across three lead-time cohorts:

| Lead-Time Cohort | Days Out | Observations | Median Flight Fare (₱) | Median Hotel Rate (₱) | Median `LBPI` | Max `LBPI` | Avg Search Score |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Advance Window (`>20d`)** | 29.0 | 17 | ₱2,457 | ₱1,885 | 1.00x | 1.04x | 57.53 |
| **Mid Window (`8–20d`)** | 14.0 | 13 | ₱2,695 | ₱1,960 | 1.05x | 1.47x | 76.77 |
| **Surge Window (`<=7d`)** | 4.0 | 6 | ₱4,827 | ₱2,133 | 1.74x | 4.74x | 84.50 |

- **Key Finding:** Google Trends search interest strongly tracks `MNL–BCD` median festival airfares at lag `0d` (Spearman $\rho = 0.6103$, $p = 7.8 \times 10^{-5}$), remaining significant through `1d–3d` lags ($\rho = 0.5653 \rightarrow 0.4996$). Hotel rates show no significant correlation with search interest ($\rho = 0.0558$, $p = 0.746$) and maintain a steady `+5%–10%` median festival premium. Booking flights more than `14–20` days ahead avoids last-week minimum fares that reach `4.74x` (`₱9,080`) the advance-booking floor (`₱1,915`).

---

## Dashboard

`scripts/build_dashboard.py` generates a self-contained static dashboard at `dashboard/index.html` (deployed via `.github/workflows/pages.yml`), featuring:
1. **Overview KPI Cards:** `LBPI`, `Flight FPPR %`, `Hotel FPPR %`, and peak daily flight surge velocity ($\Delta\text{Flight}_{1\text{d}}$), dynamically filtered by lead-time cohort.
2. **Interactive Dual-Axis Timeline:** Compares Google Trends (`Weekly Sum` or `Daily Index`) against flight/hotel prices (`Raw Price ₱` or `FPPR %`).
3. **Segments & Lagged Correlation:** Side-by-side comparison of Lead-Time Cohorts (`>20d`, `8–20d`, `<=7d`) and `0d–3d` Spearman $\rho$ values.

To view it locally, open `dashboard/index.html` in any browser after running the pipeline.

The dashboard is published as a static site: [Open the live project](https://www.naehum-dela-cruz.dev/dep-data-engineering-naehum/).

### Portfolio Summary

Built a reproducible data pipeline that turns daily travel-price and search-interest snapshots into a quality-checked analytical dataset, decision-focused KPIs, and an interactive public dashboard. The analysis found a strong same-day relationship between Google Trends interest and observed airfare prices (`ρ = 0.610`, `p < 0.001`), while hotel premiums stayed comparatively steady. This is an observational signal—not evidence that search interest causes fare increases.

### Demo Script (5–7 Minutes)

1. **Problem and audience (45 sec):** Explain that travelers want to know when MNL–BCD fares rise before MassKara, and that local hospitality businesses may also care about pre-festival demand.
2. **Data and pipeline (1 min):** Show how scheduled snapshots from Google Flights, Google Hotels, and Google Trends move through JSONL ingestion, validation and transformation, SQLite/KPI analysis, and dashboard generation.
3. **Key finding (1 min):** Highlight the flight correlation (`ρ = 0.610`) and the contrast with hotel rates, which showed no meaningful relationship with search interest.
4. **Dashboard walkthrough (2 min):** Compare the lead-time cohorts, select the `≤7d` filter, and switch between price and premium views. Point out the surge-window median LBPI of `1.74x` and maximum of `4.74x`.
5. **Limitations and next steps (1 min):** Emphasize that the dataset covers one festival season, one route, and observed quotes rather than bookings or inventory. Mention multi-year tracking and route expansion as future opportunities.

---

## How To Run

Run all commands from the repository root.

### 1. Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the full pipeline (using stored raw data — Recommended)

```powershell
python scripts/run_pipeline.py
```

This runs transformation, SQL analysis, Path B KPI/segmentation exports, and dashboard generation in order.

### 3. (Optional) Include live API ingestion

Create a `.env` file in the project root with your API keys:

```env
SERPAPI_API_KEY=your_serpapi_key
APIFY_API_KEY=your_apify_key
```

Then run:

```powershell
python scripts/run_pipeline.py --with-ingest
```

### 4. (Optional) Run individual steps

```powershell
python scripts/ingest.py
python scripts/transform.py
python scripts/run_sql_analysis.py
python scripts/run_path_b_analysis.py
python scripts/build_dashboard.py
```

### 5. Dashboard

Open `dashboard\index.html` with a compatible browser to view the dashboard.

---

## Assumptions & Limitations

- **Observational Quotes Only:** Prices only reflect publicly listed Google Flights and Google Hotels quotes.
- **API Pagination Ceiling:** Scrapers only return up to ~20 results per query.
- **Confounding with Lead Time:** `days_to_festival` acts as a common confounder—search interest and late-stage airfare surges both peak in the final 7 days, so correlation does not imply direct causation.
- **Small Surge-Window Sample:** The `<=7d` cohort spans 6 observation days, so medians are prioritized over means to limit outlier skew.
- **Single-Event Scope:** Data covers the 2026 MassKara Festival window (`Oct 9–13, 2026`) on one route (`MNL–BCD`); multi-year seasonality is not yet captured.

---

## Next Steps

- **Multi-Year Tracking:** Repeat ingestion across future MassKara seasons to separate festival-specific demand from annual fare inflation.
- **Automated Alerts:** Add a lightweight notification check when `LBPI` crosses `1.5x` or 7-day search velocity spikes.
- **Route Expansion:** Extend the pipeline to encompass routes such as  `CEB–BCD` and `DVO–BCD` to compare regional surge behavior.
