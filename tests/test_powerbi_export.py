"""Tests for Power BI CSV exports, schemas, Power Query M, and DAX artifacts."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pandas as pd
import requests

from economic_tracker.config import Settings
from economic_tracker.fred_client import FredClient
from economic_tracker.pipeline import run_pipeline
from economic_tracker.powerbi_export import (
    POWERBI_DATE_COLUMNS,
    POWERBI_ECONOMIC_COLUMNS,
    POWERBI_METADATA_COLUMNS,
    POWERBI_PIPELINE_COLUMNS,
    POWERBI_QUALITY_COLUMNS,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_powerbi_csv_exports_and_schemas(
    tmp_settings: Settings,
    sample_fred_series_payloads: dict[str, dict[str, object]],
) -> None:
    session = MagicMock(spec=requests.Session)

    def _side_effect(url, params=None, timeout=None):
        resp = MagicMock(spec=requests.Response)
        resp.status_code = 200
        resp.headers = {}
        resp.json.return_value = sample_fred_series_payloads[params["series_id"]]
        return resp

    session.get.side_effect = _side_effect
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    status = run_pipeline(settings=tmp_settings, full_refresh=True, client=client)
    assert status.status == "SUCCESS"

    pbi_dir = tmp_settings.powerbi_data_dir
    econ = pd.read_csv(pbi_dir / "powerbi_economic_data.csv")
    meta = pd.read_csv(pbi_dir / "powerbi_indicator_metadata.csv")
    dim_date = pd.read_csv(pbi_dir / "powerbi_date_dimension.csv")
    p_status = pd.read_csv(pbi_dir / "powerbi_pipeline_status.csv")
    q_rep = pd.read_csv(pbi_dir / "powerbi_quality_report.csv")

    assert list(econ.columns) == POWERBI_ECONOMIC_COLUMNS
    assert list(meta.columns) == POWERBI_METADATA_COLUMNS
    assert list(dim_date.columns) == POWERBI_DATE_COLUMNS
    assert list(p_status.columns) == POWERBI_PIPELINE_COLUMNS
    assert list(q_rep.columns) == POWERBI_QUALITY_COLUMNS

    # Missing DGS10 observation must remain NaN, never replaced with 0
    missing_rows = econ[econ["is_missing"] == True]  # noqa: E712
    assert not missing_rows.empty
    assert missing_rows["value"].isna().all()

    # DimDate must be contiguous from min to max observation date
    parsed_dates = pd.to_datetime(dim_date["date"])
    assert parsed_dates.is_monotonic_increasing
    assert (parsed_dates.diff().dropna().dt.days == 1).all()


def test_powerbi_m_and_dax_artifacts_present_and_safe() -> None:
    m_path = PROJECT_ROOT / "powerbi" / "power_query" / "load_datasets.m"
    dax_path = PROJECT_ROOT / "powerbi" / "dax" / "measures.dax"
    assert m_path.exists()
    assert dax_path.exists()

    m_text = m_path.read_text(encoding="utf-8")
    assert "FRED_API_KEY" not in m_text
    assert "api.stlouisfed.org" not in m_text
    assert "pGitHubOwner" in m_text
    assert "powerbi_economic_data.csv" in m_text

    dax_text = dax_path.read_text(encoding="utf-8")
    for measure in [
        "Latest Indicator Value =",
        "Previous Available Indicator Value =",
        "Year-over-Year CPI Inflation =",
        "Previous CPI YoY Inflation =",
        "Federal Funds Rate =",
        "Treasury Yield =",
        "Approximate Real Policy Rate =",
        "USD/INR Latest Value =",
        "USD/EUR Latest Value =",
        "Total Observation Count =",
        "Last Successful Pipeline Run =",
        "Data Quality Score =",
    ]:
        assert measure in dax_text
