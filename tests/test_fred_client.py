"""Unit tests for the FRED API client."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import requests

from economic_tracker.config import Settings
from economic_tracker.fred_client import (
    FredApiError,
    FredAuthenticationError,
    FredClient,
    FredRateLimitError,
    FredResponseError,
)


def _mock_response(status_code: int, json_data: object = None, text: str = "", headers=None):
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.text = text
    resp.headers = headers or {}
    if isinstance(json_data, Exception):
        resp.json.side_effect = json_data
    else:
        resp.json.return_value = json_data
    return resp


def test_fred_client_requires_https(tmp_settings: Settings) -> None:
    tmp_settings.fred_base_url = "http://api.stlouisfed.org/fred/series/observations"
    with pytest.raises(ValueError, match="HTTPS"):
        FredClient(settings=tmp_settings)


def test_fred_client_requires_valid_key(tmp_settings: Settings) -> None:
    tmp_settings.fred_api_key = "your_fred_api_key_here"
    with pytest.raises(FredAuthenticationError):
        FredClient(settings=tmp_settings)


def test_fetch_observations_success_and_pagination(tmp_settings: Settings) -> None:
    tmp_settings.page_limit = 2
    session = MagicMock(spec=requests.Session)
    session.get.side_effect = [
        _mock_response(
            200,
            {
                "count": 3,
                "observations": [
                    {"date": "2024-01-01", "value": "5.33"},
                    {"date": "2024-02-01", "value": "5.33"},
                ],
            },
        ),
        _mock_response(
            200,
            {
                "count": 3,
                "observations": [
                    {"date": "2024-03-01", "value": "5.33"},
                ],
            },
        ),
    ]

    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    obs, meta = client.fetch_observations("FEDFUNDS", observation_start="2024-01-01")

    assert len(obs) == 3
    assert meta["pages_fetched"] == 2
    assert session.get.call_count == 2


def test_fetch_invalid_api_key_400(tmp_settings: Settings) -> None:
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _mock_response(
        400,
        {
            "error_code": 400,
            "error_message": "Bad Request. The value for variable api_key is not valid.",
        },
    )
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    with pytest.raises(FredAuthenticationError):
        client.fetch_observations("FEDFUNDS")


def test_fetch_malformed_json(tmp_settings: Settings) -> None:
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _mock_response(200, ValueError("Invalid JSON"), text="{bad")
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    with pytest.raises(FredResponseError, match="Malformed JSON"):
        client.fetch_observations("FEDFUNDS")


def test_fetch_timeout_retries_and_fails(tmp_settings: Settings) -> None:
    session = MagicMock(spec=requests.Session)
    session.get.side_effect = requests.Timeout("timed out")
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    with pytest.raises(FredApiError, match="Timeout"):
        client.fetch_observations("FEDFUNDS")
    assert session.get.call_count == tmp_settings.max_retries + 1


def test_fetch_rate_limit_retries_then_succeeds(tmp_settings: Settings) -> None:
    session = MagicMock(spec=requests.Session)
    session.get.side_effect = [
        _mock_response(429, headers={"Retry-After": "0"}),
        _mock_response(
            200, {"count": 1, "observations": [{"date": "2024-01-01", "value": "5.33"}]}
        ),
    ]
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    obs, _ = client.fetch_observations("FEDFUNDS")
    assert len(obs) == 1
    assert session.get.call_count == 2


def test_fetch_rate_limit_exhausted(tmp_settings: Settings) -> None:
    session = MagicMock(spec=requests.Session)
    session.get.return_value = _mock_response(429, headers={"Retry-After": "0"})
    client = FredClient(settings=tmp_settings, session=session, sleep_fn=lambda _: None)
    with pytest.raises(FredRateLimitError):
        client.fetch_observations("FEDFUNDS")
