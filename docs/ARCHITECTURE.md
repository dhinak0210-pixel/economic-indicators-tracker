# System Architecture

## Overview

The **Global Economic Intelligence Platform** uses a zero-cost, serverless-static architecture powered by Python, SQLite, GitHub Actions, and GitHub Pages.

## High-Level Architecture Diagram

```mermaid
flowchart LR
    FRED["Official FRED API (HTTPS)"] -->|FRED_API_KEY| EXTRACT["Extract Layer (fred_client.py, extract.py)"]
    EXTRACT -->|Raw JSON| RAW["data/raw/*.json"]
    EXTRACT --> TRANSFORM["Transform Layer (transform.py)"]
    SQLITE[("SQLite Historical Store\ndata/processed/economic_tracker.db")] <-->|Incremental Merge & Idempotent Upsert| TRANSFORM
    TRANSFORM --> QUALITY["Data Quality Engine (quality.py)"]
    QUALITY -->|quality_report.json| META["data/metadata/*.json"]
    TRANSFORM -->|Atomic Write| PROC["data/processed/ (CSV & JSON)"]
    PROC --> PAGES["GitHub Pages Static Host"]
    META --> PAGES
    DASH["Dashboard (HTML5 / CSS3 / Plotly.js)"] --> PAGES
    USER["Public User Browser"] -->|HTTPS GET| PAGES
```

## Automated CI/CD & Scheduled ETL Flow

```mermaid
flowchart TD
    CRON["GitHub Actions Cron (06:00 UTC Daily)"] --> ETL["daily-etl.yml"]
    MANUAL["Manual workflow_dispatch"] --> ETL
    ETL --> PY["Run python -m economic_tracker.pipeline"]
    PY --> VAL["Validate quality_report.json & tests"]
    VAL -->|Pass & Changed| COMMIT["Commit & Push data/ to main"]
    VAL -->|Fail| PRESERVE["Preserve Last-Known-Good Data & Fail Visibly"]
    COMMIT --> DEPLOY["deploy-pages.yml"]
    DEPLOY --> LIVE["Public GitHub Pages Dashboard"]
```

## Module Responsibilities

- `config.py`: Central indicator catalog (`INDICATORS`, `DERIVED_INDICATORS`), freshness thresholds, and `Settings.from_env()`.
- `logging_config.py`: JSON structured logging with `SecretRedactionFilter`.
- `models.py`: Pydantic v2 data contracts (`RawObservation`, `ProcessedObservation`, `IndicatorMetadata`, `QualityReport`, `PipelineStatus`).
- `fred_client.py`: HTTPS client with timeouts, exponential backoff, rate-limit handling, and pagination.
- `extract.py`: Incremental watermark computation (`latest_date - 14 days`) and atomic raw JSON persistence.
- `transform.py`: Date/numeric normalization, deduplication, `CPI_YOY_INFLATION`, `APPROX_REAL_POLICY_RATE`, and freshness classification.
- `storage.py`: Idempotent SQLite upserts (`PRIMARY KEY (series_id, observation_date)`) and atomic CSV/JSON writers.
- `quality.py`: 10 automated checks producing a 0–100 `quality_score` and `ERROR`/`WARNING`/`INFO` breakdown.
- `pipeline.py`: End-to-end orchestrator preserving previous valid datasets on total API failure.
