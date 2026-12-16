"""Extraction layer for fetching historical and incremental FRED observations."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from economic_tracker.config import INDICATORS, IndicatorSpec, Settings
from economic_tracker.fred_client import FredApiError, FredClient
from economic_tracker.models import RawObservation, SeriesRunStatus

logger = logging.getLogger("economic_tracker.extract")


@dataclass
class ExtractionResult:
    """Result of extracting observations for all configured indicators."""

    observations_by_series: dict[str, list[RawObservation]]
    series_statuses: list[SeriesRunStatus]
    retrieval_timestamp: datetime
    any_success: bool
    all_succeeded: bool


def atomic_write_json(target_path: Path, payload: Any) -> None:
    """Write JSON atomically using a temporary file in the same directory."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, default=str)
            handle.write("\n")
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def compute_incremental_start(
    latest_existing_date: date | None,
    default_start: str,
    overlap_days: int,
) -> str:
    """Determine observation_start date for incremental or full extraction."""
    if latest_existing_date is None:
        return default_start
    start_date = latest_existing_date - timedelta(days=overlap_days)
    default_dt = datetime.strptime(default_start, "%Y-%m-%d").date()
    return max(start_date, default_dt).isoformat()


def extract_all_indicators(
    client: FredClient,
    settings: Settings,
    latest_dates_by_series: dict[str, date | None] | None = None,
    indicators: dict[str, IndicatorSpec] | None = None,
    full_refresh: bool = False,
) -> ExtractionResult:
    """Extract observations for all configured FRED indicators and persist raw JSON."""
    specs = indicators or INDICATORS
    latest_dates = latest_dates_by_series or {}
    retrieval_ts = datetime.now(UTC)

    observations_by_series: dict[str, list[RawObservation]] = {}
    statuses: list[SeriesRunStatus] = []

    for series_id in specs:
        existing_latest = None if full_refresh else latest_dates.get(series_id)
        obs_start = compute_incremental_start(
            latest_existing_date=existing_latest,
            default_start=settings.default_observation_start,
            overlap_days=settings.incremental_overlap_days,
        )

        logger.info(
            "Extracting series %s starting from %s (incremental=%s)",
            series_id,
            obs_start,
            existing_latest is not None,
        )

        try:
            obs_list, meta = client.fetch_observations(
                series_id=series_id,
                observation_start=obs_start,
            )
            observations_by_series[series_id] = obs_list

            raw_payload = {
                "series_id": series_id,
                "retrieval_timestamp": retrieval_ts.isoformat(),
                "observation_start": obs_start,
                "observation_count": len(obs_list),
                "pages_fetched": meta.get("pages_fetched", 1),
                "observations": [obs.model_dump() for obs in obs_list],
            }
            raw_path = settings.raw_dir / f"{series_id}_raw.json"
            atomic_write_json(raw_path, raw_payload)

            latest_obs_date = obs_list[-1].date if obs_list else None
            statuses.append(
                SeriesRunStatus(
                    series_id=series_id,
                    status="SUCCESS",
                    observations_fetched=len(obs_list),
                    records_total=len(obs_list),
                    latest_observation_date=latest_obs_date,
                )
            )
        except FredApiError as exc:
            logger.error("Failed to extract %s: %s", series_id, exc)
            statuses.append(
                SeriesRunStatus(
                    series_id=series_id,
                    status="FAILED",
                    observations_fetched=0,
                    error_type=type(exc).__name__,
                    error_message=str(exc),
                )
            )
        except Exception as exc:
            logger.exception("Unexpected error extracting %s", series_id)
            statuses.append(
                SeriesRunStatus(
                    series_id=series_id,
                    status="FAILED",
                    observations_fetched=0,
                    error_type=type(exc).__name__,
                    error_message=f"Unexpected extraction failure: {type(exc).__name__}",
                )
            )

    any_success = any(s.status == "SUCCESS" for s in statuses)
    all_succeeded = all(s.status == "SUCCESS" for s in statuses)

    return ExtractionResult(
        observations_by_series=observations_by_series,
        series_statuses=statuses,
        retrieval_timestamp=retrieval_ts,
        any_success=any_success,
        all_succeeded=all_succeeded,
    )
