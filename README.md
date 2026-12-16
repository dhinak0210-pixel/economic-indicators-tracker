# Global Economic Intelligence Platform

Automated, zero-cost macroeconomic intelligence platform collecting official indicators from the Federal Reserve Economic Data (FRED) API, validating data quality, computing derived metrics, persisting historical records, and publishing an interactive dark-navy financial analytics dashboard to GitHub Pages.

## 1. Business Problem

Macroeconomic analysts, engineers, and decision-makers often rely on manual CSV downloads from disparate portals to track interest rates, inflation, FX rates, labor markets, and GDP. Manual workflows are error-prone, lack automated quality checks, and do not provide continuous historical monitoring.

## 2. Project Objectives

- Automate daily extraction of 7 core macroeconomic indicators from FRED.
- Preserve native observation frequencies without fabricating daily values or replacing missing values with zeros.
- Compute derived analytical indicators (`CPI_YOY_INFLATION` and `APPROX_REAL_POLICY_RATE`).
- Enforce a 10-check Data Quality Engine with a 0–100 quality score.
- Persist idempotent historical records in SQLite, CSV, and JSON.
- Publish a responsive, read-only financial dashboard at **$0 infrastructure cost**.

## 3. Main Features

- **Resilient FRED Client**: HTTPS-only, timeouts, exponential backoff retries, rate-limit handling, pagination, and Pydantic validation.
- **Incremental & Idempotent ETL**: Watermark-based incremental retrieval with 14-day overlap for revisions and SQLite `ON CONFLICT` upserts.
- **Data Quality Engine**: 10 structured checks distinguishing `ERROR`, `WARNING`, and `INFO` while respecting weekend/holiday gaps.
- **Interactive Dashboard**: 8 sections (Global KPIs, Interest Rates, Inflation, Currencies, Employment, GDP, Pipeline Monitoring, Historical Data Explorer with CSV export).
- **Automated CI/CD**: Pinned GitHub Actions for CI (`ci.yml`), daily 06:00 UTC ETL (`daily-etl.yml`), and GitHub Pages deployment (`deploy-pages.yml`).

## 4. Architecture Diagram

```mermaid
flowchart LR
    FRED["FRED API (HTTPS)"] --> ETL["Python ETL Pipeline"]
    ETL --> RAW["data/raw/*.json"]
    ETL --> DB[("SQLite DB")]
    ETL --> PROC["data/processed/ (CSV & JSON)"]
    ETL --> META["data/metadata/ (Status & Quality)"]
    PROC --> PAGES["GitHub Pages Dashboard (Plotly.js)"]
    META --> PAGES
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed diagrams.

## 5. Technologies Used

- **Backend**: Python 3.11+, Pandas, NumPy, Requests, Pydantic, python-dotenv
- **Storage**: SQLite, CSV, JSON
- **Frontend**: HTML5, CSS3, Vanilla JavaScript, Plotly.js
- **Testing & Quality**: Pytest, pytest-cov, Ruff, pip-audit
- **Automation & Hosting**: GitHub Actions, GitHub Pages

## 6. Data Source Details

All base series are sourced from **Federal Reserve Economic Data (FRED)**, Federal Reserve Bank of St. Louis:
`FEDFUNDS`, `DGS10`, `CPIAUCSL`, `DEXINUS`, `DEXUSEU`, `UNRATE`, `GDP`.
See [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) for full schemas and formulas.

## 7. Installation Instructions

```bash
git clone https://github.com/<your-username>/economic-indicators-tracker.git
cd economic-indicators-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
```

## 8. FRED API Setup

```bash
cp .env.example .env
# Edit .env and set FRED_API_KEY=<your_fred_api_key>
```

## 9. Local Execution

```bash
python -m economic_tracker.pipeline
```

## 10. Testing Instructions

```bash
ruff check src/ tests/
pytest --cov=src/economic_tracker --cov-report=term-missing
pip-audit -r requirements.txt
```

## 11. GitHub Actions & Deployment

- Configure `FRED_API_KEY` in **Settings &rarr; Secrets and variables &rarr; Actions**.
- Enable **Settings &rarr; Pages &rarr; Source: GitHub Actions**.
- See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/OPERATIONS.md](docs/OPERATIONS.md).

## 12. Security Practices

- Zero hardcoded credentials; `.env` is gitignored.
- Structured logs redact `FRED_API_KEY` and `api_key=...` parameters.
- GitHub Actions use least-privilege permissions and SHA-pinned actions.
- See [SECURITY.md](SECURITY.md).

## 13. Known Limitations & Future Improvements

- **Static JSON Scaling**: Suitable for decades of macro series; multi-million-row tick data would require partitioning.
- **Future Improvements**: Add recession shading (USREC), multi-country CPI comparisons, and Playwright browser E2E tests in CI.
