# Power BI Integration Architecture

## End-to-End Zero-Cost Data Flow

Power BI consumes the **exact same** validated macroeconomic datasets produced by the Python ETL pipeline—no separate data collection pipeline is created.

```mermaid
flowchart LR
    FRED["FRED API (HTTPS)"] -->|FRED_API_KEY in GitHub Secret| ETL["Python ETL Pipeline\n(GitHub Actions 06:00 UTC)"]
    ETL --> VAL["10-Check Data Quality Engine"]
    VAL --> CSV["powerbi/data/*.csv\n(Committed to GitHub main)"]
    CSV -->|Public Raw HTTPS URL\n(No API Key)| PQ["Power Query M\n(Web.Contents)"]
    PQ --> PBI["Power BI Semantic Model\n(Scheduled Refresh in My workspace)"]
    PBI --> RPT["5-Page Power BI Report"]
```

## Two Independent Schedules

1. **GitHub Actions ETL Schedule (`daily-etl.yml`)**:
   - Runs daily at `06:00 UTC` (plus manual `workflow_dispatch`).
   - Extracts FRED data, validates quality, and commits updated `powerbi/data/*.csv` files to `main`.
2. **Power BI Service Semantic-Model Refresh Schedule**:
   - Configured independently in Power BI Service (**My workspace → Semantic model → Settings → Refresh**), e.g., daily at `07:00 UTC` (after the `06:00 UTC` ETL finishes).
   - Updating a CSV on GitHub does **not** automatically trigger a Power BI refresh until the Power BI Service scheduled refresh is configured and verified.
