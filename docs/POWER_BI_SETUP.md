# Power BI Setup Guide

## Prerequisites

- **Power BI Desktop** (Windows) or **Power BI Service** (`https://app.powerbi.com`, Free / Pro account).
- Note: Power BI Desktop is not natively available on Ubuntu Linux; author the `.pbix` on Windows (or Power BI Service Web Dataflow/Semantic Model) using the provided Power Query M and DAX scripts.

## Step 1: Configure Power Query Parameters

In Power BI Desktop (**Home → Transform data → Manage Parameters**), create:
- `pGitHubOwner`: `dhinak0210-pixel`
- `pGitHubRepo`: `economic-indicators-tracker`
- `pBranch`: `main`
- `pPowerBiDataPath`: `powerbi/data`

## Step 2: Load Public CSV Datasets (Web Connector)

Use the Power Query M code in [powerbi/power_query/load_datasets.m](../powerbi/power_query/load_datasets.m):
- Loads `powerbi_economic_data.csv`, `powerbi_indicator_metadata.csv`, `powerbi_date_dimension.csv`, `powerbi_pipeline_status.csv`, and `powerbi_quality_report.csv` from `https://raw.githubusercontent.com/...`.
- Set Data Source Credentials to **Anonymous** (public repository; **zero `FRED_API_KEY` anywhere in Power Query**).

## Step 3: Build Relationships & Add DAX Measures

1. Configure single-direction `1:*` relationships per [docs/POWER_BI_DATA_MODEL.md](POWER_BI_DATA_MODEL.md).
2. Mark `DimDate` as the Date Table (`DimDate[date]`).
3. Create the 11 measures from [powerbi/dax/measures.dax](../powerbi/dax/measures.dax).
4. Build the 5 report pages per [powerbi/documentation/report_design_spec.md](../powerbi/documentation/report_design_spec.md).

## Free-Tier Alternatives if Web Scheduled Refresh is Restricted

- If your Power BI Free account or tenant blocks scheduled refresh for `Web.Contents` without a gateway, use **Power BI Desktop → Refresh** manually on demand and re-publish to **My workspace**, or rely on the live zero-cost **GitHub Pages** dashboard for automated daily updates.
