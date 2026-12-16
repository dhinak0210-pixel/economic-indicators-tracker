"""Shared Pytest fixtures with realistic synthetic FRED API data."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from economic_tracker.config import Settings


@pytest.fixture
def tmp_settings(tmp_path: Path) -> Settings:
    """Provide isolated Settings pointing to a temporary project root."""
    return Settings(
        project_root=tmp_path,
        fred_api_key="test_dummy_key_1234567890",
        request_timeout_seconds=5,
        max_retries=2,
        backoff_factor=0.01,
        default_observation_start="2024-01-01",
        incremental_overlap_days=14,
        page_limit=1000,
    )


def _monthly_dates(start_year: int, start_month: int, count: int) -> list[str]:
    dates = []
    y, m = start_year, start_month
    for _ in range(count):
        dates.append(f"{y:04d}-{m:02d}-01")
        m += 1
        if m > 12:
            m = 1
            y += 1
    return dates


def _weekday_dates(end_date: date, business_days: int) -> list[str]:
    result = []
    curr = end_date
    while len(result) < business_days:
        if curr.weekday() < 5:
            result.append(curr.isoformat())
        curr -= timedelta(days=1)
    result.reverse()
    return result


@pytest.fixture
def sample_fred_series_payloads() -> dict[str, dict[str, object]]:
    """Return synthetic FRED API JSON payloads for all 7 configured indicators."""
    today = date.today()
    # 16 monthly points ending at the previous month
    end_ym = (today.year * 12 + (today.month - 1)) - 1
    start_ym = end_ym - 15
    m_dates = _monthly_dates(start_ym // 12, (start_ym % 12) + 1, 16)
    d_dates = _weekday_dates(today - timedelta(days=1), 20)

    # Quarterly dates (6 quarters ending at the most recent completed quarter)
    curr_q_start_month = ((today.month - 1) // 3) * 3 + 1
    end_q_ym = (today.year * 12 + (curr_q_start_month - 1)) - 3
    q_dates = []
    for offset in range(5, -1, -1):
        ym = end_q_ym - (offset * 3)
        q_dates.append(f"{ym // 12:04d}-{(ym % 12) + 1:02d}-01")

    return {
        "FEDFUNDS": {
            "count": len(m_dates),
            "observations": [
                {"date": d, "value": f"{5.25 - (i * 0.05):.2f}"}
                for i, d in enumerate(m_dates)
            ],
        },
        "DGS10": {
            "count": len(d_dates),
            "observations": [
                {"date": d, "value": "." if i == 3 else f"{4.10 + (i * 0.01):.2f}"}
                for i, d in enumerate(d_dates)
            ],
        },
        "CPIAUCSL": {
            "count": len(m_dates),
            "observations": [
                {"date": d, "value": f"{300.0 + (i * 0.8):.3f}"}
                for i, d in enumerate(m_dates)
            ],
        },
        "DEXINUS": {
            "count": len(d_dates),
            "observations": [
                {"date": d, "value": f"{83.50 + (i * 0.05):.2f}"}
                for i, d in enumerate(d_dates)
            ],
        },
        "DEXUSEU": {
            "count": len(d_dates),
            "observations": [
                {"date": d, "value": f"{1.0800 + (i * 0.001):.4f}"}
                for i, d in enumerate(d_dates)
            ],
        },
        "UNRATE": {
            "count": len(m_dates),
            "observations": [
                {"date": d, "value": f"{3.8 + (i * 0.02):.1f}"}
                for i, d in enumerate(m_dates)
            ],
        },
        "GDP": {
            "count": len(q_dates),
            "observations": [
                {"date": d, "value": f"{28000.0 + (i * 250.0):.1f}"}
                for i, d in enumerate(q_dates)
            ],
        },
    }
