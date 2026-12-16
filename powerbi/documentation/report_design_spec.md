# Power BI Report Design Specification (5 Pages)

Theme: Dark Navy Financial (`#070D1A` canvas, `#131F37` card backgrounds, `#F1F5F9` primary text, `#38BDF8` / `#22C55E` / `#F59E0B` / `#EF4444` accents).

## Page 1: Executive Overview
- **Top KPI Row (Cards)**:
  - `[Federal Funds Rate]` (`FEDFUNDS`)
  - `[Treasury Yield]` (`DGS10`)
  - `[Year-over-Year CPI Inflation]` (`CPI_YOY_INFLATION`)
  - `[USD/INR Latest Value]` (`DEXINUS`)
  - `UNRATE` (`[Latest Indicator Value]` filtered to `UNRATE`)
- **Indicator Summary Table**:
  - `DimIndicator[series_id]`, `indicator_name`, `native_frequency`, `last_available_observation_date`, `latest_value`, `data_freshness_status`
- **Historical Overview Line Chart**:
  - X-axis: `DimDate[date]`, Y-axis: `[Latest Indicator Value]`, Legend: `DimIndicator[indicator_name]` with `DimDate[year]` and `DimIndicator[category]` slicers.

## Page 2: Interest Rate Analysis
- **Cards**: `[Federal Funds Rate]`, `[Treasury Yield]`, `[Approximate Real Policy Rate]` (with subtitle: *"Approximation: FEDFUNDS - CPI YoY"*).
- **Line Chart 1**: `FEDFUNDS` vs `DGS10` over `DimDate[date]`.
- **Line Chart 2**: `FEDFUNDS` vs `APPROX_REAL_POLICY_RATE` over `DimDate[date]` with `0%` reference line.

## Page 3: Inflation Analysis
- **Cards**: `[Year-over-Year CPI Inflation]`, `CPIAUCSL` Latest Index.
- **Area/Line Chart**: `CPI_YOY_INFLATION` over `DimDate[date]` with `2.0%` constant reference line.
- **Line Chart**: `CPIAUCSL` Index level over `DimDate[date]`.

## Page 4: Currency Analysis
- **Cards**: `[USD/INR Latest Value]`, `[USD/EUR Latest Value]`.
- **Line Chart 1**: `DEXINUS` (INR per USD) over `DimDate[date]`.
- **Line Chart 2**: `DEXUSEU` (USD per EUR) over `DimDate[date]`.

## Page 5: Data Engineering Monitoring
- **Cards**: `[Last Successful Pipeline Run]`, `[Data Quality Score]`, `[Total Observation Count]`, `PipelineStatus[status]`.
- **Table 1 (Indicator Freshness)**: `DimIndicator` columns (`series_id`, `native_frequency`, `last_available_observation_date`, `record_count`, `missing_count`, `data_freshness_status`).
- **Table 2 (Quality Findings)**: `QualityReport` columns (`severity`, `check_name`, `series_id`, `message`).
