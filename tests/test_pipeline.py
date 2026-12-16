"""Integration tests for the end-to-end ETL pipeline."""

from __future__ import annotations

import json
import sqlite3
from unittest.mock import MagicMock

import requests

from economic_tracker.config import INDICATORS, Settings
from economic_tracker.fred_client import FredClient
from economic_tracker.pipeline import run_pipeline


def _build_mock_session(payloads: dict[str, dict[str, object]]) -> MagicMock:
    session = MagicMock(spec=requests.Session)

    def _side_effect(url, params=None, timeout=None):
        series_id = params["series_id"]
        resp = MagicMock(spec=requests.Response)
        resp.status_code = 200
        resp.headers = {}
        resp.json.return_value = payloads[series_id]
        return resp

    session.get.side_effect = _side_effect
    return session


def test_full_pipeline_execution_and_idempotency(
    tmp_settings: Settings,
    sample_fred_series_payloads: dict[str, dict[str, object]],
) -> None:
    session = _build_mock_session(sample_fred_series_payloads)
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)

    status_1 = run_pipeline(settings=tmp_settings, full_refresh=True, client=client)
    assert status_1.status == "SUCCESS"
    assert status_1.quality_status == "PASS"
    assert (tmp_settings.processed_dir / "economic_data.csv").exists()
    assert (tmp_settings.processed_dir / "economic_data.json").exists()
    assert (tmp_settings.processed_dir / "dashboard_series.json").exists()
    assert (tmp_settings.metadata_dir / "indicators_metadata.json").exists()
    assert (tmp_settings.metadata_dir / "quality_report.json").exists()
    assert (tmp_settings.metadata_dir / "pipeline_status.json").exists()
    assert tmp_settings.sqlite_db_path.exists()

    for sid in INDICATORS:
        assert (tmp_settings.raw_dir / f"{sid}_raw.json").exists()

    # Run a second time incrementally -> must remain idempotent (same record count)
    status_2 = run_pipeline(settings=tmp_settings, full_refresh=False, client=client)
    assert status_2.status == "SUCCESS"
    assert status_2.total_records == status_1.total_records

    with sqlite3.connect(tmp_settings.sqlite_db_path) as conn:
        db_count = conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    assert db_count == status_1.total_records


def test_pipeline_preserves_previous_valid_data_on_total_api_failure(
    tmp_settings: Settings,
    sample_fred_series_payloads: dict[str, dict[str, object]],
) -> None:
    # First run succeeds
    good_session = _build_mock_session(sample_fred_series_payloads)
    good_client = FredClient(settings=tmp_settings, session=good_session, sleep_fn=lambda _: None)
    status_1 = run_pipeline(settings=tmp_settings, full_refresh=True, client=good_client)
    assert status_1.status == "SUCCESS"
    previous_csv = (tmp_settings.processed_dir / "economic_data.csv").read_text(encoding="utf-8")

    # Second run fails completely (network outage)
    bad_session = MagicMock(spec=requests.Session)
    bad_session.get.side_effect = requests.ConnectionError("DNS resolution failed")
    bad_client = FredClient(settings=tmp_settings, session=bad_session, sleep_fn=lambda _: None)

    status_2 = run_pipeline(settings=tmp_settings, full_refresh=False, client=bad_client)
    assert status_2.status == "FAILED"
    assert status_2.preserved_previous_data is True
    assert status_2.last_successful_run is not None

    # Previous valid processed CSV must remain untouched
    current_csv = (tmp_settings.processed_dir / "economic_data.csv").read_text(encoding="utf-8")
    assert current_csv == previous_csv

    status_json = json.loads(
        (tmp_settings.metadata_dir / "pipeline_status.json").read_text(encoding="utf-8")
    )
    assert status_json["status"] == "FAILED"
    assert status_json["preserved_previous_data"] is True
