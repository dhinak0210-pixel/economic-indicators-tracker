# Power BI DAX Measures Reference

All DAX measures are stored in [powerbi/dax/measures.dax](../powerbi/dax/measures.dax).

## Frequency-Safety Design

Because `FactEconomicObservations` contains **Daily** (`DGS10`, `DEXINUS`, `DEXUSEU`), **Monthly** (`FEDFUNDS`, `CPIAUCSL`, `UNRATE`, `CPI_YOY_INFLATION`, `APPROX_REAL_POLICY_RATE`), and **Quarterly** (`GDP`) series, DAX measures:
- Filter explicitly to `FactEconomicObservations[is_missing] = FALSE()` and non-blank values.
- Look up the exact maximum valid `observation_date` per series rather than assuming all series share today's date.
- Read `CPI_YOY_INFLATION` and `APPROX_REAL_POLICY_RATE` directly from pre-validated ETL series rather than applying naive `DATEADD(..., -1, YEAR)` across mixed frequencies.

## Measure Catalog

1. `Latest Indicator Value` — Latest non-missing observation in the active filter context.
2. `Previous Available Indicator Value` — Second-most-recent valid observation date for the active indicator.
3. `Year-over-Year CPI Inflation` — Latest `CPI_YOY_INFLATION` value.
4. `Previous CPI YoY Inflation` — Second-most-recent `CPI_YOY_INFLATION` observation for month-to-month inflation comparison.
5. `Federal Funds Rate` — Latest `FEDFUNDS` value.
5. `Treasury Yield` — Latest `DGS10` value.
6. `Approximate Real Policy Rate` — Latest `APPROX_REAL_POLICY_RATE` (explicitly an approximation).
7. `USD/INR Latest Value` — Latest `DEXINUS` value.
8. `USD/EUR Latest Value` — Latest `DEXUSEU` value.
9. `Total Observation Count` — `COUNTROWS(FactEconomicObservations)`.
10. `Last Successful Pipeline Run` — `MAX(PipelineStatus[last_successful_run])`.
11. `Data Quality Score` — `MAX(PipelineStatus[quality_score])`.
