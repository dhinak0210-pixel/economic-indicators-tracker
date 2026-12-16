# Data Dictionary

## Base FRED Indicators

| Series ID | Indicator Name | Description | Units | Native Frequency | Freshness Warn / Error (Days) |
| --- | --- | --- | --- | --- | --- |
| `FEDFUNDS` | Federal Funds Rate | Federal Funds Effective Rate | Percent | Monthly | 45 / 90 |
| `DGS10` | 10-Year Treasury Yield | 10-Year Treasury Constant Maturity Rate | Percent | Daily | 7 / 21 |
| `CPIAUCSL` | Consumer Price Index | CPI for All Urban Consumers: All Items | Index 1982-1984=100 | Monthly | 45 / 90 |
| `DEXINUS` | USD / INR Exchange Rate | Indian Rupees per US Dollar | INR per USD | Daily | 10 / 25 |
| `DEXUSEU` | USD / EUR Exchange Rate | US Dollars per Euro | USD per EUR | Daily | 10 / 25 |
| `UNRATE` | US Unemployment Rate | US Unemployment Rate | Percent | Monthly | 45 / 90 |
| `GDP` | US Gross Domestic Product | US Nominal GDP (SAAR) | Billions of Dollars | Quarterly | 185 / 240 |

## Derived Indicators

| Series ID | Name | Formula | Notes |
| --- | --- | --- | --- |
| `CPI_YOY_INFLATION` | CPI Year-over-Year Inflation | `((CPI_t / CPI_{t-12m}) - 1) * 100` | Matched by exact `(year - 1, month)` |
| `APPROX_REAL_POLICY_RATE` | Approximate Real Policy Rate | `FEDFUNDS_t - CPI_YOY_INFLATION_t` | **Approximation only**; not an official real interest rate |

## Processed Observation Schema (`economic_data.csv` & `economic_data.json`)

| Column | Type | Description |
| --- | --- | --- |
| `series_id` | string | FRED or derived series identifier |
| `indicator_name` | string | Human-readable indicator title |
| `description` | string | Detailed series description |
| `observation_date` | string (`YYYY-MM-DD`) | Official observation date |
| `value` | float \| null | Numeric value (`null` / empty when FRED reports `.`) |
| `units` | string | Measurement units |
| `native_frequency` | string | `Daily`, `Monthly`, or `Quarterly` |
| `source` | string | Source attribution |
| `retrieval_timestamp` | string (ISO-8601 UTC) | UTC timestamp of ETL extraction |
| `is_missing` | boolean | `true` if observation value was missing (`.`) |
| `is_derived` | boolean | `true` for locally computed derived indicators |
