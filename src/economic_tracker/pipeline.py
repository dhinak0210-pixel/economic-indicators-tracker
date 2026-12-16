"""End-to-end ETL pipeline orchestrator and CLI entrypoint."""

from __future__ import annotations

import argparse
import logging
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from economic_tracker.config import INDICATORS, Settings
from economic_tracker.extract import extract_all_indicators
from economic_tracker.fred_client import FredClient
from economic_tracker.logging_config import configure_logging
from economic_tracker.models import PipelineStatus
from economic_tracker.powerbi_export import export_powerbi_datasets
from economic_tracker.quality import validate_dataset
from economic_tracker.storage import (
    get_latest_observation_dates,
    load_observations_from_sqlite,
    load_previous_last_successful_run,
    record_pipeline_run_sqlite,
    upsert_observations_sqlite,
    write_dashboard_series_json,
    write_economic_data_csv,
    write_economic_data_json,
    write_indicators_metadata_json,
    write_pipeline_status_json,
    write_quality_report_json,
)
from economic_tracker.transform import (
    STANDARD_COLUMNS,
    normalize_series_observations,
    transform_dataset,
)

logger = logging.getLogger("economic_tracker.pipeline")


def run_pipeline(
    settings: Settings,
    full_refresh: bool = False,
    client: FredClient | None = None,
) -> PipelineStatus:
    """Execute Extract -> Transform -> Validate -> Load with last-known-good preservation."""
    started_at = datetime.now(UTC)
    run_id = uuid.uuid4().hex[:12]

    fred_client = client or FredClient(settings=settings)
    latest_dates = {} if full_refresh else get_latest_observation_dates(settings.sqlite_db_path)

    extraction = extract_all_indicators(
        client=fred_client,
        settings=settings,
        latest_dates_by_series=latest_dates,
        full_refresh=full_refresh,
    )

    prev_last_success = load_previous_last_successful_run(settings)

    if not extraction.any_success:
        completed_at = datetime.now(UTC)
        errors = [
            f"{s.series_id}: {s.error_message}"
            for s in extraction.series_statuses
            if s.status == "FAILED"
        ]
        status = PipelineStatus(
            run_id=run_id,
            status="FAILED",
            started_at=started_at,
            completed_at=completed_at,
            duration_seconds=round((completed_at - started_at).total_seconds(), 3),
            last_successful_run=prev_last_success,
            preserved_previous_data=True,
            total_records=0,
            quality_score=None,
            quality_status="NOT_RUN",
            series_statuses=extraction.series_statuses,
            errors=errors,
        )
        write_pipeline_status_json(settings.metadata_dir / "pipeline_status.json", status)
        logger.error("ETL pipeline failed for all series; preserved previous valid datasets.")
        return status

    # Normalize newly extracted base series
    new_frames: list[pd.DataFrame] = []
    for series_id, raw_obs in extraction.observations_by_series.items():
        spec = INDICATORS[series_id]
        norm_df = normalize_series_observations(
            series_id=series_id,
            raw_observations=raw_obs,
            spec=spec,
            retrieval_timestamp=extraction.retrieval_timestamp,
        )
        if not norm_df.empty:
            new_frames.append(norm_df)

    # Merge with existing SQLite historical observations (incremental & partial-failure safe)
    existing_base_df = (
        pd.DataFrame(columns=STANDARD_COLUMNS)
        if full_refresh
        else load_observations_from_sqlite(settings.sqlite_db_path, include_derived=False)
    )

    frames_to_merge = [f for f in [existing_base_df, *new_frames] if not f.empty]
    if frames_to_merge:
        merged_base = pd.concat(frames_to_merge, ignore_index=True)
        merged_base = merged_base.drop_duplicates(
            subset=["series_id", "observation_date"], keep="last"
        )
    else:
        merged_base = pd.DataFrame(columns=STANDARD_COLUMNS)

    # Transform: compute derived metrics and build metadata
    processed_df, metadata_list = transform_dataset(
        base_df=merged_base,
        retrieval_timestamp=extraction.retrieval_timestamp,
    )

    # Update total record counts in series_statuses
    for s_status in extraction.series_statuses:
        series_rows = processed_df[processed_df["series_id"] == s_status.series_id]
        s_status.records_total = int(len(series_rows))
        if not series_rows.empty and s_status.latest_observation_date is None:
            s_status.latest_observation_date = str(series_rows["observation_date"].max())

    # Validate data quality
    quality_report = validate_dataset(df=processed_df, metadata=metadata_list)

    # Persist outputs atomically + idempotent SQLite
    upsert_observations_sqlite(settings.sqlite_db_path, processed_df)
    write_economic_data_csv(settings.processed_dir / "economic_data.csv", processed_df)
    write_economic_data_json(
        settings.processed_dir / "economic_data.json",
        processed_df,
        generated_at=extraction.retrieval_timestamp,
    )
    write_dashboard_series_json(
        settings.processed_dir / "dashboard_series.json",
        processed_df,
        generated_at=extraction.retrieval_timestamp,
    )
    write_indicators_metadata_json(
        settings.metadata_dir / "indicators_metadata.json",
        metadata_list,
        generated_at=extraction.retrieval_timestamp,
    )
    write_quality_report_json(settings.metadata_dir / "quality_report.json", quality_report)

    completed_at = datetime.now(UTC)
    overall_run_status = "SUCCESS" if extraction.all_succeeded else "PARTIAL_FAILURE"
    errors = [
        f"{s.series_id}: {s.error_message}"
        for s in extraction.series_statuses
        if s.status == "FAILED"
    ]

    status = PipelineStatus(
        run_id=run_id,
        status=overall_run_status,
        started_at=started_at,
        completed_at=completed_at,
        duration_seconds=round((completed_at - started_at).total_seconds(), 3),
        last_successful_run=completed_at if extraction.all_succeeded else prev_last_success,
        preserved_previous_data=not extraction.all_succeeded,
        total_records=int(len(processed_df)),
        quality_score=quality_report.quality_score,
        quality_status=quality_report.overall_status,
        series_statuses=extraction.series_statuses,
        errors=errors,
    )
    write_pipeline_status_json(settings.metadata_dir / "pipeline_status.json", status)
    record_pipeline_run_sqlite(settings.sqlite_db_path, status)
    export_powerbi_datasets(
        output_dir=settings.powerbi_data_dir,
        processed_df=processed_df,
        metadata=metadata_list,
        quality_report=quality_report,
        pipeline_status=status,
    )

    logger.info(
        "ETL pipeline completed with status=%s records=%d quality_score=%.2f",
        status.status,
        status.total_records,
        quality_report.quality_score,
    )
    return status


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for running the Economic Indicators Tracker ETL pipeline."""
    parser = argparse.ArgumentParser(
        description="Run the Global Economic Intelligence Platform ETL pipeline."
    )
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="Ignore incremental watermarks and re-fetch full historical window.",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Optional override for project root directory.",
    )
    args = parser.parse_args(argv)

    try:
        settings = Settings.from_env(project_root=args.project_root, require_api_key=True)
    except ValueError as exc:
        configure_logging(json_format=True)
        logger.error("Configuration error: %s", exc)
        return 1

    configure_logging(json_format=True, secrets=[settings.fred_api_key])
    status = run_pipeline(settings=settings, full_refresh=args.full_refresh)
    return 0 if status.status == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
