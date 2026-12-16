# Report Spec — Global Economic Intelligence Platform

## Report identity
- Report name: `EconomicIndicators`
- Semantic model: `EconomicIndicators` (new Star Schema model deployed alongside the report)
- Audience: Macroeconomic analysts, portfolio reviewers, data & platform engineers
- Primary purpose: Track US & global macroeconomic indicators from FRED (rates, inflation, FX, labor, GDP) alongside automated ETL pipeline & data quality health
- Delivery target: Microsoft Fabric / Power BI workspace `Economic Indicators Tracker` (`15b48d83-43c9-410c-8565-01b1edb8b59f`) + local PBIP (`powerbi/pbip/`)

## Semantic model binding
- Entry mode:          `Local Model` (greenfield PBIP `EconomicIndicators.SemanticModel` + `EconomicIndicators.Report`, then published to Fabric workspace `Economic Indicators Tracker`)
- Workspace name:      `Economic Indicators Tracker`
- Workspace ID:        `15b48d83-43c9-410c-8565-01b1edb8b59f`
- Model name:          `EconomicIndicators`
- Model ID:            `pending_deployment`
- connectionString:    `byPath ../EconomicIndicators.SemanticModel` (rebound to deployed Model ID upon Fabric publish)

## User decisions and constraints
- Scope: 5-page Power BI report + Star Schema semantic model built from the 5 public GitHub CSV datasets (`powerbi/data/*.csv`)
- Page count: 5 pages (`Executive Overview`, `Interest Rate Analysis`, `Inflation Analysis`, `Currency Analysis`, `Data Engineering Monitoring`)
- Interactivity: Report-wide `page_navigator` in header/nav strip, Year dropdown & Category/Indicator slicers, cross-filtering between dimensions and facts
- Design direction: Dark Navy Financial (`#070D1A` canvas, `#131F37` card surfaces, `#F1F5F9` text, `#38BDF8` / `#22C55E` / `#F59E0B` / `#EF4444` accents)
- Publishing: Deploy semantic model + report to Fabric workspace `Economic Indicators Tracker` (`15b48d83-43c9-410c-8565-01b1edb8b59f`) and refresh semantic model from GitHub raw CSVs; public *Publish to web* remains gated on explicit approval after deployment
- Tooling: Ubuntu Linux environment (`fab` CLI + Fabric REST API + local PBIP/TMDL/PBIR authoring; Power BI Desktop is unavailable on Linux)
- Model edit permissions: Full greenfield model creation authorized in `Economic Indicators Tracker` workspace
- Accessibility: WCAG AA contrast on dark navy (`#F1F5F9` on `#131F37` > 12:1), non-color status badges, descriptive alt text on all visuals
- Data caveats: Mixed native frequencies (`Daily`, `Monthly`, `Quarterly`); `APPROX_REAL_POLICY_RATE` is explicitly labeled an approximation; missing observations (`.` in FRED) stay `null`/blank

## Narrative
- Core story: Provide an authoritative, automated macroeconomic cockpit linking policy rates, yields, inflation, FX movements, labor, and GDP with transparent ETL & data quality observability.
- Audience promise: Every number is traceable to official FRED releases with exact observation dates and automated quality verification.
- Key questions answered:
  1. What are the latest policy rate, Treasury yield, inflation, FX, unemployment, and GDP readings?
  2. How do nominal policy rates compare to Treasury yields and the approximate real policy rate?
  3. How has CPI inflation evolved relative to the 2% benchmark?
  4. How have USD/INR and USD/EUR moved over time?
  5. When did the ETL pipeline last succeed and what is the current data quality score?

## Design identity
- Tone: Dark Navy Financial Terminal
- Signature: Crisp tabular numerals paired with `#38BDF8` sky-blue callouts on `#131F37` bordered dark cards

## Page plan
1. **Macroeconomic Overview (`Executive Overview`)**
   - Archetype: `Executive`
   - Layout variant: `A` — 4-card top KPI strip, two balanced trend/comparison panels, and an indicator freshness summary table fill the full grid cleanly.
   - Purpose: Immediate 10-second scan of core macroeconomic indicators and recent trends.
   - Visuals: 4 KPI cards (`Federal Funds Rate`, `Treasury Yield`, `Year-over-Year CPI Inflation`, `USD/INR Latest Value`), line chart (`FEDFUNDS` vs `DGS10`), line chart (`CPI_YOY_INFLATION`), summary `tableEx` of all indicators.
   - Fields/measures: `DimIndicator[*]`, `DimDate[year]`, `DimDate[date]`, `[Federal Funds Rate]`, `[Treasury Yield]`, `[Year-over-Year CPI Inflation]`, `[USD/INR Latest Value]`, `[Latest Indicator Value]`.
   - Slicers/interactions: `DimDate[year]` dropdown slicer in `filters`.
2. **Interest Rate & Real Policy Dynamics (`Interest Rate Analysis`)**
   - Archetype: `Analytical`
   - Layout variant: `B` — Left filter rail (`Year` + `Indicator`) feeds a dominant policy-vs-Treasury comparison chart and a secondary nominal-vs-real rate panel plus rate table.
   - Purpose: Compare Fed policy rates, 10Y Treasury yields, and the approximate real policy rate across cycles.
   - Visuals: 2 KPI cards (`Federal Funds Rate`, `Approximate Real Policy Rate`), multi-series line chart (`FEDFUNDS` & `DGS10`), multi-series line chart (`FEDFUNDS` & `APPROX_REAL_POLICY_RATE`), historical rate `tableEx`.
   - Fields/measures: `DimDate[year]`, `DimDate[date]`, `DimIndicator[series_id]`, `DimIndicator[indicator_name]`, `[Federal Funds Rate]`, `[Treasury Yield]`, `[Approximate Real Policy Rate]`, `[Latest Indicator Value]`.
   - Slicers/interactions: `DimDate[year]` & `DimIndicator[series_id]` in left `rail`.
3. **Consumer Price & Inflation Trends (`Inflation Analysis`)**
   - Archetype: `Analytical`
   - Layout variant: `A` — Top-right year slicer, hero YoY inflation trend chart, CPI index level chart, and historical inflation table.
   - Purpose: Track CPI index levels and 12-month YoY inflation momentum.
   - Visuals: `CPI_YOY_INFLATION` area/line chart, `CPIAUCSL` index line chart, monthly CPI & YoY `tableEx`.
   - Fields/measures: `DimDate[year]`, `DimDate[date]`, `DimIndicator[series_id]`, `[Year-over-Year CPI Inflation]`, `[Latest Indicator Value]`.
   - Slicers/interactions: `DimDate[year]` dropdown slicer in `filters`.
4. **FX Benchmarks: USD/INR & USD/EUR (`Currency Analysis`)**
   - Archetype: `Comparative`
   - Layout variant: `A` — Side-by-side daily FX trend charts (`DEXINUS` and `DEXUSEU`) with top summary KPIs and recent FX history table.
   - Purpose: Compare daily dollar strength against INR and EUR.
   - Visuals: 2 KPI cards (`USD/INR Latest Value`, `USD/EUR Latest Value`), `DEXINUS` line chart, `DEXUSEU` line chart, FX observations `tableEx`.
   - Fields/measures: `DimDate[year]`, `DimDate[date]`, `DimIndicator[series_id]`, `[USD/INR Latest Value]`, `[USD/EUR Latest Value]`, `[Latest Indicator Value]`.
   - Slicers/interactions: `DimDate[year]` dropdown slicer in `filters`.
5. **ETL Health & Data Quality Monitor (`Data Engineering Monitoring`)**
   - Archetype: `Operational`
   - Layout variant: `A` — Top operational KPI strip (`Last Successful Pipeline Run`, `Data Quality Score`, `Total Observation Count`, `PipelineStatus[status]`), indicator freshness table, and quality findings log table.
   - Purpose: Verify automated ETL freshness, record completeness, and quality findings.
   - Visuals: 4 monitoring KPI cards, `DimIndicator` freshness `tableEx`, `QualityReport` findings `tableEx`.
   - Fields/measures: `[Last Successful Pipeline Run]`, `[Data Quality Score]`, `[Total Observation Count]`, `PipelineStatus[status]`, `DimIndicator[*]`, `QualityReport[*]`.
   - Slicers/interactions: `QualityReport[severity]` dropdown slicer in `filters`.

## Design system summary
- Theme name + base palette: `Dark Navy Financial` (`#070D1A` canvas, `#131F37` card/visual background, `#233354` subtle borders, `#F1F5F9` primary text, `#94A3B8` secondary text).
- Color semantics: `#38BDF8` (`FEDFUNDS` / primary accent), `#818CF8` (`DGS10`), `#F59E0B` (`CPI_YOY_INFLATION` / warnings), `#22C55E` (`APPROX_REAL_POLICY_RATE` / `GDP` / healthy), `#A78BFA` (`DEXUSEU`), `#EF4444` (`UNRATE` / errors).
- Typography pairing: `Segoe UI Semibold` headers + `Segoe UI` body + tabular figures for KPIs and tables.
- Layout pattern: `1920 x 1080` FHD 12x12 grid, `32px` outer margin, `24px` gutter, `8px` coordinate snap.
- Accessibility commitments: Minimum 7:1 text contrast on dark navy cards, explicit status text alongside color indicators, alt-text on all visuals.

## Model requirements
- Existing measures: None (greenfield `EconomicIndicators.SemanticModel`).
- New measures (11): `Latest Indicator Value`, `Previous Available Indicator Value`, `Year-over-Year CPI Inflation`, `Federal Funds Rate`, `Treasury Yield`, `Approximate Real Policy Rate`, `USD/INR Latest Value`, `USD/EUR Latest Value`, `Total Observation Count`, `Last Successful Pipeline Run`, `Data Quality Score`.
- New calculated columns: None required (all calendar & indicator attributes pre-computed in `powerbi/data/*.csv`).
- Relationship/sort requirements: Single-direction `1:*` from `DimIndicator[series_id]`, `DimDate[date]`, `DimFrequency[native_frequency]`, and `DimDataSource[source]`; `DimDate` marked as official Date Table (`DimDate[date]`); `DimDate[month_name]` sorted by `DimDate[month_number]`.

## Canonical design contract

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Dark Navy Financial Terminal"
    signature: "Tabular numerals with sky-blue top-accented dark cards (#131F37 on #070D1A)"
  archetype: Executive
  navigation_model: page_navigator
  color_map:
    - measure: FactEconomicObservations[Federal Funds Rate]
      color: "#38BDF8"
      tint: "#0E2A47"
    - measure: FactEconomicObservations[Treasury Yield]
      color: "#818CF8"
      tint: "#1C2147"
    - measure: FactEconomicObservations[Year-over-Year CPI Inflation]
      color: "#F59E0B"
      tint: "#3B280A"
    - measure: FactEconomicObservations[Approximate Real Policy Rate]
      color: "#22C55E"
      tint: "#0C3320"
    - measure: FactEconomicObservations[USD/INR Latest Value]
      color: "#38BDF8"
      tint: "#0E2A47"
    - measure: FactEconomicObservations[USD/EUR Latest Value]
      color: "#A78BFA"
      tint: "#281D47"
    - measure: FactEconomicObservations[Latest Indicator Value]
      color: "#38BDF8"
      tint: "#0E2A47"
    - measure: PipelineStatus[Data Quality Score]
      color: "#22C55E"
      tint: "#0C3320"
    - measure: FactEconomicObservations[Total Observation Count]
      color: "#38BDF8"
      tint: "#0E2A47"
    - measure: PipelineStatus[Last Successful Pipeline Run]
      color: "#94A3B8"
      tint: "#1E293B"
  pages:
    - name: "Executive Overview"
      role: landing
      archetype: Executive
      layout_variant: A
      variant_rationale: "Seven indicators span diverse domains, so a 4-KPI top row, two core macro trend panels, and an all-indicator freshness summary table provide complete coverage."
      navigation:
        - element: page_navigator
          action: PageNavigation
          label: "Navigation"
      page_background: "#070D1A"
      layout_summary: "Top header + year slicer, 4-card KPI strip, dual macro trend charts (rates & inflation), and indicator summary table."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 9, 2]
            filters: [9, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            trend:   [1, 4, 7, 9]
            hero:    [7, 4, 13, 9]
            detail:  [1, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Global Macroeconomic Overview — Official FRED Indicators"
            purpose: "State the executive macroeconomic scope and FRED provenance."
          - id: year_slicer
            region: filters
            kind: slicer
            field_bindings: DimDate[year]
            slicer_type: dropdown
            slot: 1
            of: 1
          - id: kpi_fedfunds
            region: kpis
            kind: cardVisual
            purpose: "What is the latest Federal Funds Rate?"
            field_bindings: FactEconomicObservations[Federal Funds Rate]
            color_strategy: measure_match
            slot: 1
            of: 4
          - id: kpi_dgs10
            region: kpis
            kind: cardVisual
            purpose: "What is the latest 10-Year Treasury Yield?"
            field_bindings: FactEconomicObservations[Treasury Yield]
            color_strategy: measure_match
            slot: 2
            of: 4
          - id: kpi_cpi_yoy
            region: kpis
            kind: cardVisual
            purpose: "What is the latest CPI YoY Inflation rate?"
            field_bindings: FactEconomicObservations[Year-over-Year CPI Inflation]
            color_strategy: measure_match
            slot: 3
            of: 4
          - id: kpi_usdinr
            region: kpis
            kind: cardVisual
            purpose: "What is the latest USD/INR exchange rate?"
            field_bindings: FactEconomicObservations[USD/INR Latest Value]
            color_strategy: measure_match
            slot: 4
            of: 4
          - id: macro_rates_trend
            region: trend
            kind: lineChart
            purpose: "How are policy and long-term Treasury rates trending?"
            field_bindings: { Category: DimDate[date], Series: DimIndicator[indicator_name], Y: FactEconomicObservations[Latest Indicator Value] }
            color_strategy: measure_match
          - id: inflation_hero_trend
            region: hero
            kind: lineChart
            purpose: "How has CPI YoY inflation evolved over time?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[Year-over-Year CPI Inflation] }
            color_strategy: measure_match
          - id: indicator_summary_table
            region: detail
            kind: tableEx
            purpose: "What is the latest observation date, value, and freshness for every indicator?"
            field_bindings: [DimIndicator[series_id], DimIndicator[indicator_name], DimIndicator[native_frequency], DimIndicator[last_available_observation_date], DimIndicator[latest_value], DimIndicator[data_freshness_status]]
            sort_policy: category_asc
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: detail
            pct_of_content: 36
          balance_rationale: "KPI strip (18%), dual macro charts (45%), and all-indicator freshness summary table (36%) fill the content grid with zero dead bands."

    - name: "Interest Rate Analysis"
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "Comparing nominal rates, yields, and approximate real policy rates requires a left filter rail for year and indicator selection alongside two wide time-series panels."
      navigation:
        - element: page_navigator
          action: PageNavigation
          label: "Navigation"
      page_background: "#070D1A"
      layout_summary: "Header band, left filter rail, 2-card rate KPI strip, two stacked rate comparison charts, and a detailed observations table."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 13, 2]
            rail:    [1, 2, 3, 13]
            kpis:    [3, 2, 13, 4]
            hero:    [3, 4, 13, 7]
            charts:  [3, 7, 13, 10]
            detail:  [3, 10, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Interest Rate Analytics — Nominal Policy, 10Y Yield & Approximate Real Rate"
            purpose: "Frame nominal vs real rate dynamics with approximation disclosure."
          - id: rail_year_slicer
            region: rail
            kind: slicer
            field_bindings: DimDate[year]
            slicer_type: list
            slot: 1
            of: 2
          - id: rail_series_slicer
            region: rail
            kind: slicer
            field_bindings: DimIndicator[series_id]
            slicer_type: list
            slot: 2
            of: 2
          - id: kpi_fed_rate
            region: kpis
            kind: cardVisual
            purpose: "What is the current Federal Funds Rate?"
            field_bindings: FactEconomicObservations[Federal Funds Rate]
            color_strategy: measure_match
            slot: 1
            of: 2
          - id: kpi_real_rate
            region: kpis
            kind: cardVisual
            purpose: "What is the current Approximate Real Policy Rate (FEDFUNDS minus CPI YoY)?"
            field_bindings: FactEconomicObservations[Approximate Real Policy Rate]
            color_strategy: measure_match
            slot: 2
            of: 2
          - id: rates_comparison_chart
            region: hero
            kind: lineChart
            purpose: "How do FEDFUNDS and 10Y Treasury Yield move relative to each other?"
            field_bindings: { Category: DimDate[date], Series: DimIndicator[series_id], Y: FactEconomicObservations[Latest Indicator Value] }
            color_strategy: measure_match
          - id: real_rate_chart
            region: charts
            kind: lineChart
            purpose: "When has the approximate real policy rate been positive vs negative?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[Approximate Real Policy Rate] }
            color_strategy: measure_match
          - id: rates_detail_table
            region: detail
            kind: tableEx
            purpose: "What are the exact historical rate observations?"
            field_bindings: [FactEconomicObservations[observation_date], DimIndicator[series_id], FactEconomicObservations[value], DimIndicator[units]]
            sort_policy: category_asc
        space_audit:
          content_cell_count: 110
          placed_cell_count: 110
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: hero
            pct_of_content: 27
          balance_rationale: "Two 3-row time-series charts, a 2-row KPI header, and a 3-row detail table balance analytical depth without crowding."

    - name: "Inflation Analysis"
      role: detail
      archetype: Analytical
      layout_variant: A
      variant_rationale: "Inflation analysis centers on CPI YoY percentage changes alongside the underlying CPIAUCSL price index level."
      navigation:
        - element: page_navigator
          action: PageNavigation
          label: "Navigation"
      page_background: "#070D1A"
      layout_summary: "Header with year slicer, 2 KPI cards, side-by-side YoY inflation and CPI level charts, and historical CPI table."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 9, 2]
            filters: [9, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            hero:    [1, 4, 7, 9]
            trend:   [7, 4, 13, 9]
            detail:  [1, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Inflation Analytics — Consumer Price Index & YoY Rate"
            purpose: "Track headline CPI level and derived 12-month YoY inflation."
          - id: year_slicer
            region: filters
            kind: slicer
            field_bindings: DimDate[year]
            slicer_type: dropdown
            slot: 1
            of: 1
          - id: kpi_yoy_inf
            region: kpis
            kind: cardVisual
            purpose: "What is the latest YoY CPI inflation rate?"
            field_bindings: FactEconomicObservations[Year-over-Year CPI Inflation]
            color_strategy: measure_match
            slot: 1
            of: 2
          - id: kpi_prev_inf
            region: kpis
            kind: cardVisual
            purpose: "What was the prior period observation for comparison?"
            field_bindings: FactEconomicObservations[Previous Available Indicator Value]
            color_strategy: measure_match
            slot: 2
            of: 2
          - id: cpi_yoy_chart
            region: hero
            kind: lineChart
            purpose: "How has CPI Year-over-Year inflation fluctuated across cycles?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[Year-over-Year CPI Inflation] }
            color_strategy: measure_match
          - id: cpi_level_chart
            region: trend
            kind: lineChart
            purpose: "How has the underlying CPIAUCSL price index grown?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[Latest Indicator Value] }
            color_strategy: measure_match
          - id: inflation_table
            region: detail
            kind: tableEx
            purpose: "What are the exact monthly CPI and YoY inflation observations?"
            field_bindings: [FactEconomicObservations[observation_date], DimIndicator[series_id], FactEconomicObservations[value], DimIndicator[units]]
            sort_policy: category_asc
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: hero
            pct_of_content: 23
          balance_rationale: "Balanced dual 5-row charts for YoY rate and index level, 2-row KPI strip, and 4-row detail table."

    - name: "Currency Analysis"
      role: detail
      archetype: Comparative
      layout_variant: A
      variant_rationale: "Two daily currency pairs (USD/INR and USD/EUR) have distinct scales, so side-by-side dedicated trend charts prevent scale distortion."
      navigation:
        - element: page_navigator
          action: PageNavigation
          label: "Navigation"
      page_background: "#070D1A"
      layout_summary: "Header with year slicer, 2 FX KPI cards, dedicated USD/INR and USD/EUR daily line charts, and FX observations table."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 9, 2]
            filters: [9, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            left:    [1, 4, 7, 9]
            right:   [7, 4, 13, 9]
            detail:  [1, 9, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Currency Analytics — Daily USD/INR & USD/EUR Benchmarks"
            purpose: "Compare daily exchange rate trends across INR and EUR."
          - id: year_slicer
            region: filters
            kind: slicer
            field_bindings: DimDate[year]
            slicer_type: dropdown
            slot: 1
            of: 1
          - id: kpi_usdinr
            region: kpis
            kind: cardVisual
            purpose: "What is the latest USD/INR exchange rate?"
            field_bindings: FactEconomicObservations[USD/INR Latest Value]
            color_strategy: measure_match
            slot: 1
            of: 2
          - id: kpi_usdeur
            region: kpis
            kind: cardVisual
            purpose: "What is the latest USD/EUR exchange rate?"
            field_bindings: FactEconomicObservations[USD/EUR Latest Value]
            color_strategy: measure_match
            slot: 2
            of: 2
          - id: dexinus_chart
            region: left
            kind: lineChart
            purpose: "How has INR per USD (DEXINUS) trended daily?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[USD/INR Latest Value] }
            color_strategy: measure_match
          - id: dexuseu_chart
            region: right
            kind: lineChart
            purpose: "How has USD per EUR (DEXUSEU) trended daily?"
            field_bindings: { Category: DimDate[date], Y: FactEconomicObservations[USD/EUR Latest Value] }
            color_strategy: measure_match
          - id: fx_table
            region: detail
            kind: tableEx
            purpose: "What are the daily exchange rate values and missing holiday flags?"
            field_bindings: [FactEconomicObservations[observation_date], DimIndicator[series_id], FactEconomicObservations[value], FactEconomicObservations[is_missing]]
            sort_policy: category_asc
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: detail
            pct_of_content: 36
          balance_rationale: "Equal 30-cell daily FX panels prevent scale distortion while leaving 4 rows for daily holiday/missing inspection."

    - name: "Data Engineering Monitoring"
      role: detail
      archetype: Operational
      layout_variant: A
      variant_rationale: "Operational monitoring requires immediate pipeline status KPIs above indicator freshness coverage and data quality findings tables."
      navigation:
        - element: page_navigator
          action: PageNavigation
          label: "Navigation"
      page_background: "#070D1A"
      layout_summary: "Header with severity filter, 4 operational KPI cards, left indicator freshness table, and right quality findings table."
      layout_contract:
        canvas:
          width: 1920
          height: 1080
          margin: 32
          gutter: 24
          snap: 8
        grid:
          columns: 12
          rows: 12
          regions:
            header:  [1, 1, 9, 2]
            filters: [9, 1, 13, 2]
            kpis:    [1, 2, 13, 4]
            left:    [1, 4, 7, 13]
            right:   [7, 4, 13, 13]
        placements:
          - id: page_title
            region: header
            kind: textbox
            text: "Data Engineering Monitoring — ETL Freshness & Quality Report"
            purpose: "Monitor pipeline execution health, freshness SLAs, and data quality findings."
          - id: severity_slicer
            region: filters
            kind: slicer
            field_bindings: QualityReport[severity]
            slicer_type: dropdown
            slot: 1
            of: 1
          - id: kpi_last_run
            region: kpis
            kind: cardVisual
            purpose: "When did the ETL pipeline last succeed?"
            field_bindings: PipelineStatus[Last Successful Pipeline Run]
            color_strategy: measure_match
            slot: 1
            of: 4
          - id: kpi_quality_score
            region: kpis
            kind: cardVisual
            purpose: "What is the overall Data Quality Score?"
            field_bindings: PipelineStatus[Data Quality Score]
            color_strategy: measure_match
            slot: 2
            of: 4
          - id: kpi_record_count
            region: kpis
            kind: cardVisual
            purpose: "How many total observations are stored?"
            field_bindings: FactEconomicObservations[Total Observation Count]
            color_strategy: measure_match
            slot: 3
            of: 4
          - id: kpi_pipeline_status
            region: kpis
            kind: cardVisual
            purpose: "What was the latest pipeline execution status?"
            field_bindings: PipelineStatus[status]
            color_strategy: none
            slot: 4
            of: 4
          - id: indicator_freshness_table
            region: left
            kind: tableEx
            purpose: "Which indicators are fresh vs stale and how many records/missing rows exist?"
            field_bindings: [DimIndicator[series_id], DimIndicator[native_frequency], DimIndicator[last_available_observation_date], DimIndicator[record_count], DimIndicator[missing_count], DimIndicator[data_freshness_status]]
            sort_policy: category_asc
          - id: quality_findings_table
            region: right
            kind: tableEx
            purpose: "What warnings or informational findings did the 10-check quality engine flag?"
            field_bindings: [QualityReport[severity], QualityReport[check_name], QualityReport[series_id], QualityReport[message]]
            sort_policy: category_asc
        space_audit:
          content_cell_count: 132
          placed_cell_count: 132
          empty_cell_pct: 0
          unplaced_regions: []
          largest_region:
            name: left
            pct_of_content: 41
          balance_rationale: "Operational monitor places 4 status KPIs above side-by-side 9-row freshness and quality audit tables."
  interaction_pattern:
    drill_targets: []
    cross_filter_rules:
      - "DimDate and DimIndicator slicers filter all FactEconomicObservations visuals on the page."
      - "PipelineStatus and QualityReport remain isolated monitoring tables on Page 5."
  accessibility:
    alt_text_strategy: "headline+trend"
    contrast_notes: "Dark navy cards (#131F37) with #F1F5F9 text provide >12:1 contrast; status columns display text labels alongside colors."
  theme:
    base: "references/design/assets/base.json adapted"
    user_overrides: "Override canvas/card/text colors to Dark Navy Financial (#070D1A / #131F37 / #F1F5F9) while preserving base.json textbox, cardVisual, and tableEx safeguards."
```

## Implementation notes
- Model changes: Create `powerbi/pbip/EconomicIndicators.SemanticModel` using TMDL (Import mode from the 5 live GitHub raw CSV URLs via `Web.Contents`), `1:*` single-direction relationships, `DimDate` marked as Date Table, and all 11 DAX measures.
- PBIR/report authoring: Create `powerbi/pbip/EconomicIndicators.Report` in PBIR format implementing all 5 pages and the Dark Navy Financial theme.
- Validation: Validate PBIR/TMDL structure and deploy both items to Fabric workspace `Economic Indicators Tracker` (`15b48d83-43c9-410c-8565-01b1edb8b59f`) via `fab import`, then bind anonymous Web connections if needed and trigger semantic model refresh.
- Desktop screenshot verification: Unavailable on Ubuntu Linux (will be explicitly reported as `NOT RUN` on Linux, while Fabric item creation, model refresh, and DAX query verification via REST API will be tested directly).
- Publishing boundary: Deploys to workspace `Economic Indicators Tracker`; public *Publish to web* will NOT be run without explicit user approval.
- Risks: Fabric `Web.Contents` refresh in the service may require anonymous datasource credential binding on the semantic model after import.
