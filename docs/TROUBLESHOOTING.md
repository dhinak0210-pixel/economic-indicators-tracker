# Troubleshooting Guide

## `FRED_API_KEY environment variable is missing or placeholder`
- Ensure `.env` exists locally (copied from `.env.example`) or `FRED_API_KEY` is exported in your shell.
- In GitHub Actions, verify `FRED_API_KEY` is set under **Settings &rarr; Secrets and variables &rarr; Actions**.

## Dashboard Shows "Unable to load economic datasets"
- If opening `dashboard/index.html` directly via `file://`, browser CORS blocks `fetch("./data/...")`. Serve via HTTP instead:
  ```bash
  # Assemble a local preview matching GitHub Pages layout
  python -m http.server 8000 --directory _site
  ```
- Ensure the ETL pipeline has run at least once so `data/processed/economic_data.json` and `data/metadata/*.json` exist.

## `STALE_WARNING` or `STALE_ERROR` in Quality Report
- Check FRED's release calendar. Official indicators (`CPIAUCSL`, `UNRATE`, `GDP`) have publication lags (monthly/quarterly).
- If a daily series (`DGS10`, `DEXINUS`, `DEXUSEU`) is stale, check whether `daily-etl.yml` failed or was paused due to 60 days of repository inactivity.
