# Power BI Star Schema Data Model

## Star Schema Diagram

```mermaid
erDiagram
    DimIndicator ||--o{ FactEconomicObservations : "series_id (1:N)"
    DimDate ||--o{ FactEconomicObservations : "date -> observation_date (1:N)"
    DimFrequency ||--o{ DimIndicator : "native_frequency (1:N)"
    DimDataSource ||--o{ DimIndicator : "source (1:N)"

    FactEconomicObservations {
        string series_id FK
        date observation_date FK
        number value
        boolean is_missing
        boolean is_derived
        string native_frequency
        string source
        datetimezone retrieval_timestamp
    }

    DimIndicator {
        string series_id PK
        string indicator_name
        string description
        string units
        string native_frequency FK
        string source FK
        string category
        date last_available_observation_date
        number latest_value
        number previous_value
        int record_count
        int missing_count
        string data_freshness_status
        boolean is_derived
    }

    DimDate {
        date date PK
        int year
        int quarter
        string quarter_label
        int month_number
        string month_name
        string year_month
        int day_of_week
        boolean is_weekend
        boolean is_month_start
        boolean is_quarter_start
    }

    DimFrequency {
        string native_frequency PK
        int frequency_sort_order
    }

    DimDataSource {
        string source PK
    }
```

## Relationship Rules

- **Cardinality**: All relationships are **One-to-Many (`1:*`)** from Dimension to Fact.
- **Cross-Filter Direction**: **Single** (Dimension filters Fact). Bidirectional filtering is avoided to prevent ambiguity and performance degradation.
- **Date Table**: Mark `DimDate` as the official Date Table (`DimDate[date]`) to enable Power BI time intelligence.
- **Standalone Monitoring Tables**: `PipelineStatus` and `QualityReport` remain unlinked monitoring tables for Page 5 (`Data Engineering Monitoring`).
