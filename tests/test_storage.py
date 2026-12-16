"""Tests for atomic CSV/JSON storage and idempotent SQLite persistence."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from economic_tracker.config import INDICATORS
from economic_tracker.models import RawObservation
from economic_tracker.storage import (
    get_latest_observation_dates,
    load_observations_from_sqlite,
    upsert_observations_sqlite,
    write_dashboard_series_json,
    write_economic_data_csv,
    write_economic_data_json,
)
from economic_tracker.transform import normalize_series_observations


def test_sqlite_upsert_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "economic_tracker.db"
    now = datetime.now(UTC)
    raw = [
        RawObservation(date="2024-01-01", value="5.33"),
        RawObservation(date="2024-02-01", value="."),
    ]
    df = normalize_series_observations("FEDFUNDS", raw, INDICATORS["FEDFUNDS"], now)

    upsert_observations_sqlite(db_path, df)
    upsert_observations_sqlite(db_path, df)  # Run twice

    with sqlite3.connect(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    assert count == 2

    loaded = load_observations_from_sqlite(db_path)
    assert len(loaded) == 2
    assert pd.isna(loaded.iloc[1]["value"])

    latest = get_latest_observation_dates(db_path)
    assert latest["FEDFUNDS"].isoformat() == "2024-02-01"


def test_write_csv_and_valid_json_with_nulls(tmp_path: Path) -> None:
    now = datetime.now(UTC)
    raw = [
        RawObservation(date="2024-01-01", value="4.10"),
        RawObservation(date="2024-01-02", value="."),
    ]
    df = normalize_series_observations("DGS10", raw, INDICATORS["DGS10"], now)

    csv_path = tmp_path / "economic_data.csv"
    json_path = tmp_path / "economic_data.json"
    dash_path = tmp_path / "dashboard_series.json"
    write_economic_data_csv(csv_path, df)
    write_economic_data_json(json_path, df, now)
    write_dashboard_series_json(dash_path, df, now)

    assert csv_path.exists()
    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    assert parsed["record_count"] == 2
    assert parsed["series"]["DGS10"][1]["value"] is None
    assert parsed["series"]["DGS10"][1]["is_missing"] is True

    dash_parsed = json.loads(dash_path.read_text(encoding="utf-8"))
    assert dash_parsed["record_count"] == 2
    assert dash_parsed["series"]["DGS10"] == [["2024-01-01", 4.1], ["2024-01-02", None]]
