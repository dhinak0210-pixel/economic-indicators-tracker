"""Unit tests for transformation, normalization, and derived economic metrics."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
import pytest

from economic_tracker.config import INDICATORS
from economic_tracker.models import RawObservation
from economic_tracker.transform import (
    calculate_approx_real_policy_rate,
    calculate_cpi_yoy_inflation,
    normalize_series_observations,
    parse_fred_numeric,
    transform_dataset,
)


def test_parse_fred_numeric() -> None:
    assert parse_fred_numeric("5.33") == 5.33
    assert parse_fred_numeric(".") is None
    assert parse_fred_numeric("") is None
    assert parse_fred_numeric("NaN") is None
    assert parse_fred_numeric("invalid") is None


def test_normalize_preserves_missing_as_null_and_deduplicates() -> None:
    now = datetime.now(UTC)
    raw = [
        RawObservation(date="2024-01-02", value="4.00"),
        RawObservation(date="2024-01-01", value="."),
        RawObservation(date="2024-01-02", value="4.05"),  # duplicate date, should keep latest
    ]
    df = normalize_series_observations("DGS10", raw, INDICATORS["DGS10"], now)

    assert len(df) == 2
    assert df.iloc[0]["observation_date"] == "2024-01-01"
    assert pd.isna(df.iloc[0]["value"])
    assert bool(df.iloc[0]["is_missing"]) is True
    assert df.iloc[1]["observation_date"] == "2024-01-02"
    assert df.iloc[1]["value"] == 4.05


def test_cpi_yoy_inflation_and_approx_real_policy_rate() -> None:
    now = datetime.now(UTC)
    cpi_raw = [
        RawObservation(date="2023-01-01", value="300.0"),
        RawObservation(date="2024-01-01", value="309.0"),  # +3.0% YoY
    ]
    fed_raw = [
        RawObservation(date="2023-01-01", value="4.50"),
        RawObservation(date="2024-01-01", value="5.33"),
    ]
    cpi_df = normalize_series_observations("CPIAUCSL", cpi_raw, INDICATORS["CPIAUCSL"], now)
    fed_df = normalize_series_observations("FEDFUNDS", fed_raw, INDICATORS["FEDFUNDS"], now)
    base_df = pd.concat([cpi_df, fed_df], ignore_index=True)

    yoy_df = calculate_cpi_yoy_inflation(base_df, now)
    assert len(yoy_df) == 1
    assert yoy_df.iloc[0]["observation_date"] == "2024-01-01"
    assert yoy_df.iloc[0]["value"] == pytest.approx(3.0, abs=1e-4)

    real_df = calculate_approx_real_policy_rate(base_df, yoy_df, now)
    assert len(real_df) == 1
    assert real_df.iloc[0]["value"] == pytest.approx(2.33, abs=1e-4)
    assert "approximation" in real_df.iloc[0]["description"].lower()


def test_transform_dataset_builds_metadata() -> None:
    now = datetime.now(UTC)
    cpi_raw = [
        RawObservation(date="2023-01-01", value="300.0"),
        RawObservation(date="2024-01-01", value="306.0"),
    ]
    cpi_df = normalize_series_observations("CPIAUCSL", cpi_raw, INDICATORS["CPIAUCSL"], now)
    combined, metadata = transform_dataset(cpi_df, now)

    assert "CPI_YOY_INFLATION" in combined["series_id"].values
    assert len(metadata) == len(INDICATORS) + 2
    cpi_meta = next(m for m in metadata if m.series_id == "CPIAUCSL")
    assert cpi_meta.latest_value == 306.0
    assert cpi_meta.record_count == 2
