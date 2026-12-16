# Operational Runbook

## 1. Running the ETL Pipeline Manually

```bash
source .venv/bin/activate
export FRED_API_KEY="your_actual_fred_api_key"
python -m economic_tracker.pipeline
```

For a full historical re-fetch (ignoring incremental SQLite watermarks):

```bash
python -m economic_tracker.pipeline --full-refresh
```

## 2. Triggering Scheduled Workflows Manually

1. Open the repository on GitHub.
2. Go to **Actions** &rarr; **Daily Economic ETL**.
3. Click **Run workflow** (optionally check `full_refresh`).

## 3. Investigating Failures

- Check `data/metadata/pipeline_status.json` for `status`, `errors`, `series_statuses`, and `preserved_previous_data`.
- Check `data/metadata/quality_report.json` for `overall_status`, `quality_score`, and `issues`.
- Review GitHub Actions logs for structured JSON log lines (API keys are automatically masked as `***REDACTED***`).

## 4. Recovering from FRED API Outages

- The pipeline **automatically preserves** the previous valid `data/processed/economic_data.csv`, `data/processed/economic_data.json`, and SQLite database if all series fail to extract.
- Once FRED recovers, re-run `python -m economic_tracker.pipeline` or trigger **Daily Economic ETL** manually. Incremental overlap (`14` days) will backfill any missed days.

## 5. Reprocessing Historical Data

```bash
python -m economic_tracker.pipeline --full-refresh
```

## 6. Restoring Previous Valid Datasets

If a bad commit ever reached `main`:

```bash
git log --oneline -n 5 -- data/
git checkout <last-good-commit> -- data/
git commit -m "chore(data): restore last-known-good economic datasets"
git push
```
