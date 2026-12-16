// ============================================================================
// Power Query M Scripts — Global Economic Intelligence Platform
// Zero-cost GitHub Raw CSV Web Connector (Anonymous public access; no API credentials)
// ============================================================================

// --- 1. PARAMETERS (Configure in Power BI Desktop -> Manage Parameters) ---
// pGitHubOwner     = "dhinak0210-pixel"
// pGitHubRepo      = "economic-indicators-tracker"
// pBranch          = "main"
// pPowerBiDataPath = "powerbi/data"

// --- 2. HELPER FUNCTION: fxLoadRawCsv ---
let
    fxLoadRawCsv = (FileName as text) as table =>
        let
            RelPath = pGitHubOwner & "/"
                & pGitHubRepo & "/"
                & pBranch & "/"
                & pPowerBiDataPath & "/"
                & FileName,
            Source = Csv.Document(
                Web.Contents(
                    "https://raw.githubusercontent.com",
                    [RelativePath = RelPath]
                ),
                [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
            ),
            PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
        in
            PromotedHeaders
in
    fxLoadRawCsv;


// --- 3. FACT TABLE: FactEconomicObservations ---
let
    Source = fxLoadRawCsv("powerbi_economic_data.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"series_id", type text},
            {"observation_date", type date},
            {"value", type number},
            {"is_missing", type logical},
            {"is_derived", type logical},
            {"native_frequency", type text},
            {"source", type text},
            {"retrieval_timestamp", type datetimezone}
        },
        "en-US"
    )
in
    Typed;


// --- 4. DIMENSION TABLE: DimIndicator ---
let
    Source = fxLoadRawCsv("powerbi_indicator_metadata.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"series_id", type text},
            {"indicator_name", type text},
            {"description", type text},
            {"units", type text},
            {"native_frequency", type text},
            {"source", type text},
            {"category", type text},
            {"last_available_observation_date", type date},
            {"latest_value", type number},
            {"previous_value", type number},
            {"record_count", Int64.Type},
            {"missing_count", Int64.Type},
            {"data_freshness_status", type text},
            {"is_derived", type logical},
            {"retrieval_timestamp", type datetimezone}
        },
        "en-US"
    )
in
    Typed;


// --- 5. DIMENSION TABLE: DimDate ---
let
    Source = fxLoadRawCsv("powerbi_date_dimension.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"date", type date},
            {"year", Int64.Type},
            {"quarter", Int64.Type},
            {"quarter_label", type text},
            {"month_number", Int64.Type},
            {"month_name", type text},
            {"year_month", type text},
            {"day_of_week", Int64.Type},
            {"is_weekend", type logical},
            {"is_month_start", type logical},
            {"is_quarter_start", type logical}
        },
        "en-US"
    )
in
    Typed;


// --- 6. DIMENSION TABLE: DimFrequency ---
let
    Source = DimIndicator,
    Selected = Table.SelectColumns(Source, {"native_frequency"}),
    DistinctFreq = Table.Distinct(Selected),
    AddedSort = Table.AddColumn(
        DistinctFreq,
        "frequency_sort_order",
        each if [native_frequency] = "Daily" then 1
             else if [native_frequency] = "Monthly" then 2
             else if [native_frequency] = "Quarterly" then 3
             else 99,
        Int64.Type
    )
in
    AddedSort;


// --- 7. DIMENSION TABLE: DimDataSource ---
let
    Source = DimIndicator,
    Selected = Table.SelectColumns(Source, {"source"}),
    DistinctSources = Table.Distinct(Selected)
in
    DistinctSources;


// --- 8. MONITORING TABLE: PipelineStatus ---
let
    Source = fxLoadRawCsv("powerbi_pipeline_status.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"run_id", type text},
            {"status", type text},
            {"started_at", type datetimezone},
            {"completed_at", type datetimezone},
            {"duration_seconds", type number},
            {"last_successful_run", type datetimezone},
            {"preserved_previous_data", type logical},
            {"total_records", Int64.Type},
            {"quality_score", type number},
            {"quality_status", type text},
            {"error_count", Int64.Type},
            {"errors_summary", type text}
        },
        "en-US"
    )
in
    Typed;


// --- 9. MONITORING TABLE: QualityReport ---
let
    Source = fxLoadRawCsv("powerbi_quality_report.csv"),
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"generated_at", type datetimezone},
            {"overall_status", type text},
            {"quality_score", type number},
            {"total_checks", Int64.Type},
            {"error_count", Int64.Type},
            {"warning_count", Int64.Type},
            {"info_count", Int64.Type},
            {"check_name", type text},
            {"severity", type text},
            {"series_id", type text},
            {"message", type text}
        },
        "en-US"
    )
in
    Typed;
