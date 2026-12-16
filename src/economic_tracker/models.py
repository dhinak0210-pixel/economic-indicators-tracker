"""Pydantic data contracts for the Global Economic Intelligence Platform."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class FreshnessStatus(StrEnum):
    FRESH = "FRESH"
    STALE_WARNING = "STALE_WARNING"
    STALE_ERROR = "STALE_ERROR"
    UNKNOWN = "UNKNOWN"


class Severity(StrEnum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class RawObservation(BaseModel):
    """Single observation returned by the FRED API."""

    date: str
    value: str
    realtime_start: str | None = None
    realtime_end: str | None = None

    @field_validator("date")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        datetime.strptime(v, "%Y-%m-%d")
        return v


class ProcessedObservation(BaseModel):
    """Normalized observation stored in CSV, JSON, and SQLite."""

    series_id: str
    indicator_name: str
    description: str
    observation_date: date
    value: float | None = None
    units: str
    native_frequency: str
    source: str
    retrieval_timestamp: datetime
    is_missing: bool = False
    is_derived: bool = False


class IndicatorMetadata(BaseModel):
    """Metadata and freshness summary for a single indicator."""

    series_id: str
    indicator_name: str
    description: str
    units: str
    native_frequency: str
    source: str
    category: str
    retrieval_timestamp: datetime
    last_available_observation_date: date | None = None
    latest_value: float | None = None
    previous_value: float | None = None
    record_count: int = 0
    missing_count: int = 0
    data_freshness_status: FreshnessStatus = FreshnessStatus.UNKNOWN
    is_derived: bool = False


class QualityIssue(BaseModel):
    """Single data quality finding."""

    check_name: str
    severity: Severity
    series_id: str | None = None
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class QualityReport(BaseModel):
    """Aggregated data quality validation report."""

    generated_at: datetime
    overall_status: str
    quality_score: float = Field(ge=0.0, le=100.0)
    total_checks: int
    error_count: int
    warning_count: int
    info_count: int
    issues: list[QualityIssue] = Field(default_factory=list)


class SeriesRunStatus(BaseModel):
    """Per-series ETL execution outcome."""

    series_id: str
    status: str
    observations_fetched: int = 0
    records_total: int = 0
    latest_observation_date: str | None = None
    error_type: str | None = None
    error_message: str | None = None


class PipelineStatus(BaseModel):
    """Top-level ETL pipeline execution status report."""

    run_id: str
    status: str  # SUCCESS, PARTIAL_FAILURE, FAILED
    started_at: datetime
    completed_at: datetime
    duration_seconds: float
    last_successful_run: datetime | None = None
    preserved_previous_data: bool = False
    total_records: int = 0
    quality_score: float | None = None
    quality_status: str | None = None
    series_statuses: list[SeriesRunStatus] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
