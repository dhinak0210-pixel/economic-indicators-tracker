"""Tests for the 10-check Data Quality Engine."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd

from economic_tracker.config import INDICATORS
from economic_tracker.models import RawObservation
from economic_tracker.quality import validate_dataset
from economic_tracker.transform import (
    STANDARD_COLUMNS,
    normalize_series_observations,
    transform_dataset,
)


def _build_valid_dataset(sample_fred_series_payloads: dict[str, dict[str, object]]):
    now = datetime.now(UTC)
    frames = []
    for series_id, payload in sample_fred_series_payloads.items():
        obs = [RawObservation.model_validate(item) for item in payload["observations"]]
        frames.append(normalize_series_observations(series_id, obs, INDICATORS[series_id], now))
    base_df = pd.concat(frames, ignore_index=True)
    return transform_dataset(base_df, now)


def test_quality_passes_on_valid_dataset_with_weekend_gaps(sample_fred_series_payloads) -> None:
    df, metadata = _build_valid_dataset(sample_fred_series_payloads)
    report = validate_dataset(df, metadata)

    # DGS10 has 1 missing value (INFO) and weekend gaps (<= 3 days, NOT flagged)
    assert report.overall_status == "PASS"
    assert report.error_count == 0
    assert report.quality_score == 100.0


def test_quality_detects_missing_columns() -> None:
    bad_df = pd.DataFrame({"series_id": ["FEDFUNDS"]})
    report = validate_dataset(bad_df, [])
    assert report.overall_status == "FAIL"
    assert any(i.check_name == "missing_required_columns" for i in report.issues)


def test_quality_detects_invalid_dates_and_duplicates(sample_fred_series_payloads) -> None:
    df, metadata = _build_valid_dataset(sample_fred_series_payloads)
    dup_row = df.iloc[[0]].copy()
    bad_date_row = df.iloc[[0]].copy()
    bad_date_row["observation_date"] = "not-a-date"

    corrupted = pd.concat([df, dup_row, bad_date_row], ignore_index=True)
    report = validate_dataset(corrupted, metadata)

    check_names = {i.check_name for i in report.issues}
    assert "duplicate_observations" in check_names
    assert "invalid_dates" in check_names
    assert report.overall_status == "FAIL"


def test_quality_detects_synthetic_abnormal_jump_and_out_of_range(
    sample_fred_series_payloads,
) -> None:
    df, metadata = _build_valid_dataset(sample_fred_series_payloads)
    # Inject synthetic abnormal value (e.g., negative CPI or huge jump)
    idx = df[df["series_id"] == "CPIAUCSL"].index[-1]
    df.loc[idx, "value"] = -50.0
    report = validate_dataset(df, metadata)

    check_names = {i.check_name for i in report.issues}
    assert "unexpected_value_range" in check_names
    assert report.error_count >= 1


def test_quality_detects_empty_dataset() -> None:
    df = pd.DataFrame(columns=STANDARD_COLUMNS)
    report = validate_dataset(df, [])
    assert report.overall_status == "FAIL"
    assert report.quality_score < 100.0
