# Deployment Guide (Zero-Cost GitHub Pages & Actions)

## Prerequisites

1. A **public** GitHub repository named `economic-indicators-tracker`.
2. A free FRED API key from <https://fred.stlouisfed.org/docs/api/api_key.html>.

## Step 1: Configure Repository Secret

1. Go to **Settings** &rarr; **Secrets and variables** &rarr; **Actions**.
2. Click **New repository secret**.
3. Name: `FRED_API_KEY`
4. Value: your FRED API key.

## Step 2: Enable GitHub Pages

1. Go to **Settings** &rarr; **Pages**.
2. Under **Build and deployment** &rarr; **Source**, select **GitHub Actions**.

## Step 3: Verify Workflows

1. Push to `main` to trigger `CI` (`ci.yml`) and `Deploy Dashboard to GitHub Pages` (`deploy-pages.yml`).
2. Trigger `Daily Economic ETL` (`daily-etl.yml`) via **Actions** &rarr; **Run workflow** to populate live FRED data and auto-deploy the updated dashboard.

## URL Structure

All dashboard assets (`./css/styles.css`, `./js/*.js`, `./data/...`) use relative paths so the site works seamlessly at:
`https://<username>.github.io/economic-indicators-tracker/`
