# Power BI Deployment Guide

## 1. Publish to Power BI Service (My workspace)

1. Sign in to Power BI Desktop and click **Home → Publish → My workspace**.
2. Open `https://app.powerbi.com` → **My workspace**.
3. Verify the Semantic Model and Report appear.

## 2. Configure Scheduled Refresh

1. In **My workspace**, open **Settings** for the semantic model.
2. Under **Data source credentials**, set all `Web` sources to **Anonymous** (Privacy level: **Public**).
3. Under **Refresh**, toggle **Configure a refresh schedule** ON:
   - Frequency: **Daily**
   - Time zone: **UTC**
   - Time: **06:30 AM** (30 minutes after the `06:00 UTC` GitHub Actions ETL).
4. Run **Refresh now** manually to verify zero credential or schema errors.

## 3. Public Portfolio Publishing (Publish to Web — Approval Required)

- **Safety Check**: Verify all underlying tables (`FactEconomicObservations`, `DimIndicator`, `DimDate`, `PipelineStatus`, `QualityReport`) contain **only public FRED macroeconomic data** and zero secrets or PII.
- **Tenant Gate**: *Publish to web* may be disabled by your Microsoft 365 tenant administrator.
- **Explicit Approval Gate**: Generate a public embed link (**File → Embed report → Publish to web (public)**) **only after explicit developer approval**. Never fabricate or guess a Power BI embed URL.
