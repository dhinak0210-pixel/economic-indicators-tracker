"""Power BI-ready CSV dataset exporter (Star Schema & monitoring tables)."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import pandas as pd

from economic_tracker.models import IndicatorMetadata, PipelineStatus, QualityReport
from economic_tracker.storage import _atomic_write_text

logger = logging.getLogger("economic_tracker.powerbi_export")

POWERBI_ECONOMIC_COLUMNS = [
    "series_id",
    "observation_date",
    "value",
    "is_missing",
    "is_derived",
    "native_frequency",
    "source",
    "retrieval_timestamp",
]

POWERBI_METADATA_COLUMNS = [
    "series_id",
    "indicator_name",
    "description",
    "units",
    "native_frequency",
    "source",
    "category",
    "last_available_observation_date",
    "latest_value",
    "previous_value",
    "record_count",
    "missing_count",
    "data_freshness_status",
    "is_derived",
    "retrieval_timestamp",
]

POWERBI_DATE_COLUMNS = [
    "date",
    "year",
    "quarter",
    "quarter_label",
    "month_number",
    "month_name",
    "year_month",
    "day_of_week",
    "is_weekend",
    "is_month_start",
    "is_quarter_start",
]

POWERBI_PIPELINE_COLUMNS = [
    "run_id",
    "status",
    "started_at",
    "completed_at",
    "duration_seconds",
    "last_successful_run",
    "preserved_previous_data",
    "total_records",
    "quality_score",
    "quality_status",
    "error_count",
    "errors_summary",
]

POWERBI_QUALITY_COLUMNS = [
    "generated_at",
    "overall_status",
    "quality_score",
    "total_checks",
    "error_count",
    "warning_count",
    "info_count",
    "check_name",
    "severity",
    "series_id",
    "message",
]


def build_date_dimension(df: pd.DataFrame) -> pd.DataFrame:
    """Build a contiguous DimDate calendar table spanning min to max observation dates."""
    if df.empty or "observation_date" not in df.columns:
        return pd.DataFrame(columns=POWERBI_DATE_COLUMNS)

    parsed = pd.to_datetime(df["observation_date"], format="%Y-%m-%d", errors="coerce").dropna()
    if parsed.empty:
        return pd.DataFrame(columns=POWERBI_DATE_COLUMNS)

    date_range = pd.date_range(start=parsed.min(), end=parsed.max(), freq="D")
    dim_date = pd.DataFrame(
        {
            "date": date_range.strftime("%Y-%m-%d"),
            "year": date_range.year,
            "quarter": date_range.quarter,
            "quarter_label": [
                f"Q{q}-{y}" for y, q in zip(date_range.year, date_range.quarter, strict=True)
            ],
            "month_number": date_range.month,
            "month_name": date_range.strftime("%B"),
            "year_month": date_range.strftime("%Y-%m"),
            "day_of_week": date_range.day_of_week + 1,  # 1=Mon .. 7=Sun
            "is_weekend": date_range.day_of_week >= 5,
            "is_month_start": date_range.is_month_start,
            "is_quarter_start": date_range.is_quarter_start,
        }
    )
    return dim_date[POWERBI_DATE_COLUMNS]


def export_powerbi_datasets(
    output_dir: Path,
    processed_df: pd.DataFrame,
    metadata: list[IndicatorMetadata],
    quality_report: QualityReport,
    pipeline_status: PipelineStatus,
) -> dict[str, Path]:
    """Export all 5 Power BI-ready CSV datasets atomically to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    # 1. powerbi_economic_data.csv (FactEconomicObservations)
    fact_df = (
        processed_df[POWERBI_ECONOMIC_COLUMNS].copy()
        if not processed_df.empty
        else pd.DataFrame(columns=POWERBI_ECONOMIC_COLUMNS)
    )
    fact_path = output_dir / "powerbi_economic_data.csv"
    _atomic_write_text(fact_path, fact_df.to_csv(index=False))
    written["economic_data"] = fact_path

    # 2. powerbi_indicator_metadata.csv (DimIndicator + DimFrequency + DimDataSource)
    meta_rows = [
        {
            "series_id": m.series_id,
            "indicator_name": m.indicator_name,
            "description": m.description,
            "units": m.units,
            "native_frequency": m.native_frequency,
            "source": m.source,
            "category": m.category,
            "last_available_observation_date": (
                m.last_available_observation_date.isoformat()
                if m.last_available_observation_date
                else ""
            ),
            "latest_value": m.latest_value,
            "previous_value": m.previous_value,
            "record_count": m.record_count,
            "missing_count": m.missing_count,
            "data_freshness_status": m.data_freshness_status.value,
            "is_derived": m.is_derived,
            "retrieval_timestamp": m.retrieval_timestamp.isoformat(),
        }
        for m in metadata
    ]
    meta_df = pd.DataFrame(meta_rows, columns=POWERBI_METADATA_COLUMNS)
    meta_path = output_dir / "powerbi_indicator_metadata.csv"
    _atomic_write_text(meta_path, meta_df.to_csv(index=False))
    written["indicator_metadata"] = meta_path

    # 3. powerbi_date_dimension.csv (DimDate)
    date_df = build_date_dimension(processed_df)
    date_path = output_dir / "powerbi_date_dimension.csv"
    _atomic_write_text(date_path, date_df.to_csv(index=False))
    written["date_dimension"] = date_path

    # 4. powerbi_pipeline_status.csv
    status_row = {
        "run_id": pipeline_status.run_id,
        "status": pipeline_status.status,
        "started_at": pipeline_status.started_at.isoformat(),
        "completed_at": pipeline_status.completed_at.isoformat(),
        "duration_seconds": pipeline_status.duration_seconds,
        "last_successful_run": (
            pipeline_status.last_successful_run.isoformat()
            if pipeline_status.last_successful_run
            else ""
        ),
        "preserved_previous_data": pipeline_status.preserved_previous_data,
        "total_records": pipeline_status.total_records,
        "quality_score": pipeline_status.quality_score,
        "quality_status": pipeline_status.quality_status or "",
        "error_count": len(pipeline_status.errors),
        "errors_summary": " | ".join(pipeline_status.errors),
    }
    status_df = pd.DataFrame([status_row], columns=POWERBI_PIPELINE_COLUMNS)
    status_path = output_dir / "powerbi_pipeline_status.csv"
    _atomic_write_text(status_path, status_df.to_csv(index=False))
    written["pipeline_status"] = status_path

    # 5. powerbi_quality_report.csv
    gen_at = (
        quality_report.generated_at.isoformat()
        if isinstance(quality_report.generated_at, datetime)
        else str(quality_report.generated_at)
    )
    if quality_report.issues:
        q_rows = [
            {
                "generated_at": gen_at,
                "overall_status": quality_report.overall_status,
                "quality_score": quality_report.quality_score,
                "total_checks": quality_report.total_checks,
                "error_count": quality_report.error_count,
                "warning_count": quality_report.warning_count,
                "info_count": quality_report.info_count,
                "check_name": issue.check_name,
                "severity": issue.severity.value,
                "series_id": issue.series_id or "ALL",
                "message": issue.message,
            }
            for issue in quality_report.issues
        ]
    else:
        q_rows = [
            {
                "generated_at": gen_at,
                "overall_status": quality_report.overall_status,
                "quality_score": quality_report.quality_score,
                "total_checks": quality_report.total_checks,
                "error_count": quality_report.error_count,
                "warning_count": quality_report.warning_count,
                "info_count": quality_report.info_count,
                "check_name": "all_checks_passed",
                "severity": "INFO",
                "series_id": "ALL",
                "message": "All data quality checks passed with zero issues.",
            }
        ]
    q_df = pd.DataFrame(q_rows, columns=POWERBI_QUALITY_COLUMNS)
    q_path = output_dir / "powerbi_quality_report.csv"
    _atomic_write_text(q_path, q_df.to_csv(index=False))
    written["quality_report"] = q_path

    logger.info("Exported %d Power BI CSV datasets to %s", len(written), output_dir)
    return written
