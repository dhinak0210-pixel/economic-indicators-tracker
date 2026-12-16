"""FRED API client with retry, exponential backoff, pagination, and secret-safe error handling."""

from __future__ import annotations

import logging
import time
from typing import Any

import requests
from pydantic import ValidationError

from economic_tracker.config import Settings
from economic_tracker.models import RawObservation

logger = logging.getLogger("economic_tracker.fred_client")


class FredApiError(Exception):
    """Base exception for FRED API failures."""

    def __init__(
        self, message: str, status_code: int | None = None, retryable: bool = False
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


class FredAuthenticationError(FredApiError):
    """Raised when FRED rejects the API key."""


class FredRateLimitError(FredApiError):
    """Raised when FRED rate limit is exceeded."""


class FredResponseError(FredApiError):
    """Raised when FRED returns malformed JSON or invalid payload structure."""


class FredClient:
    """Client for the official FRED series observations REST API."""

    def __init__(
        self,
        settings: Settings,
        session: requests.Session | None = None,
        sleep_fn: Any = time.sleep,
    ) -> None:
        if not settings.fred_base_url.startswith("https://"):
            raise ValueError("FRED base URL must use HTTPS.")
        if not settings.fred_api_key or settings.fred_api_key == "your_fred_api_key_here":
            raise FredAuthenticationError("FRED_API_KEY is missing or invalid.", status_code=401)

        self._settings = settings
        self._session = session or requests.Session()
        self._sleep = sleep_fn

    def fetch_observations(
        self,
        series_id: str,
        observation_start: str | None = None,
        observation_end: str | None = None,
    ) -> tuple[list[RawObservation], dict[str, Any]]:
        """Fetch all observations for a FRED series with automatic pagination.

        Returns a tuple of (validated RawObservation list, raw API metadata summary).
        """
        all_observations: list[RawObservation] = []
        raw_pages: list[dict[str, Any]] = []
        offset = 0
        limit = self._settings.page_limit

        while True:
            params: dict[str, Any] = {
                "series_id": series_id,
                "api_key": self._settings.fred_api_key,
                "file_type": "json",
                "sort_order": "asc",
                "limit": limit,
                "offset": offset,
            }
            if observation_start:
                params["observation_start"] = observation_start
            if observation_end:
                params["observation_end"] = observation_end

            payload = self._request_with_retry(series_id=series_id, params=params)
            raw_pages.append(payload)

            raw_obs = payload.get("observations")
            if not isinstance(raw_obs, list):
                raise FredResponseError(
                    f"FRED response for {series_id} missing 'observations' list."
                )

            for item in raw_obs:
                try:
                    obs = RawObservation.model_validate(item)
                    all_observations.append(obs)
                except ValidationError as exc:
                    logger.warning(
                        "Skipping invalid observation record for %s: %s",
                        series_id,
                        exc.error_count(),
                    )

            total_count = payload.get("count")
            fetched_count = len(raw_obs)
            if fetched_count == 0 or fetched_count < limit:
                break
            if isinstance(total_count, int) and offset + fetched_count >= total_count:
                break
            offset += limit

        meta = {
            "series_id": series_id,
            "pages_fetched": len(raw_pages),
            "observation_count": len(all_observations),
            "raw_pages": raw_pages,
        }
        return all_observations, meta

    def _request_with_retry(self, series_id: str, params: dict[str, Any]) -> dict[str, Any]:
        """Execute HTTPS GET request with exponential backoff for transient errors."""
        last_error: Exception | None = None
        max_attempts = max(1, self._settings.max_retries + 1)

        for attempt in range(1, max_attempts + 1):
            try:
                response = self._session.get(
                    self._settings.fred_base_url,
                    params=params,
                    timeout=self._settings.request_timeout_seconds,
                )
            except requests.Timeout as exc:
                last_error = FredApiError(
                    f"Timeout fetching FRED series {series_id} (attempt {attempt}/{max_attempts}).",
                    retryable=True,
                )
                logger.warning("FRED request timeout for %s on attempt %d", series_id, attempt)
                if attempt < max_attempts:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error from exc
            except requests.RequestException as exc:
                last_error = FredApiError(
                    f"Network error fetching FRED series {series_id}: {type(exc).__name__}",
                    retryable=True,
                )
                logger.warning(
                    "FRED network error for %s on attempt %d: %s",
                    series_id,
                    attempt,
                    type(exc).__name__,
                )
                if attempt < max_attempts:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error from exc

            status = response.status_code

            if status == 429:
                retry_after = self._parse_retry_after(response.headers.get("Retry-After"))
                delay = retry_after if retry_after is not None else self._backoff_delay(attempt)
                logger.warning("FRED rate limit (429) for %s on attempt %d", series_id, attempt)
                last_error = FredRateLimitError(
                    f"FRED API rate limit exceeded for {series_id}.",
                    status_code=429,
                    retryable=True,
                )
                if attempt < max_attempts:
                    self._sleep(delay)
                    continue
                raise last_error

            if status in (401, 403):
                raise FredAuthenticationError(
                    f"FRED API authentication failed (HTTP {status}). Verify FRED_API_KEY.",
                    status_code=status,
                    retryable=False,
                )

            if status == 400:
                message = self._extract_error_message(response)
                if "api_key" in message.lower() or "api key" in message.lower():
                    raise FredAuthenticationError(
                        "FRED API rejected credentials (HTTP 400). Verify FRED_API_KEY.",
                        status_code=400,
                        retryable=False,
                    )
                raise FredApiError(
                    f"FRED API bad request for {series_id} (HTTP 400): {message}",
                    status_code=400,
                    retryable=False,
                )

            if status >= 500:
                logger.warning(
                    "FRED server error (%d) for %s on attempt %d", status, series_id, attempt
                )
                last_error = FredApiError(
                    f"FRED server error (HTTP {status}) for {series_id}.",
                    status_code=status,
                    retryable=True,
                )
                if attempt < max_attempts:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                raise last_error

            if status != 200:
                raise FredApiError(
                    f"Unexpected HTTP {status} from FRED API for {series_id}.",
                    status_code=status,
                    retryable=False,
                )

            try:
                data = response.json()
            except ValueError as exc:
                raise FredResponseError(
                    f"Malformed JSON returned by FRED API for {series_id}.",
                    status_code=status,
                ) from exc

            if not isinstance(data, dict):
                raise FredResponseError(
                    f"Unexpected JSON root type from FRED API for {series_id}.",
                    status_code=status,
                )

            if "error_code" in data and "observations" not in data:
                err_msg = str(data.get("error_message", "Unknown FRED API error"))
                if "api_key" in err_msg.lower() or "api key" in err_msg.lower():
                    raise FredAuthenticationError(
                        "FRED API rejected credentials. Verify FRED_API_KEY.",
                        status_code=int(data.get("error_code", 400)),
                    )
                raise FredApiError(
                    f"FRED API error for {series_id}: {err_msg}",
                    status_code=int(data.get("error_code", 400)),
                )

            return data

        assert last_error is not None
        raise last_error

    def _backoff_delay(self, attempt: int) -> float:
        return float(self._settings.backoff_factor ** (attempt - 1))

    @staticmethod
    def _parse_retry_after(header_val: str | None) -> float | None:
        if not header_val:
            return None
        try:
            return max(0.0, float(header_val))
        except ValueError:
            return None

    @staticmethod
    def _extract_error_message(response: requests.Response) -> str:
        try:
            body = response.json()
            if isinstance(body, dict) and "error_message" in body:
                return str(body["error_message"])
        except ValueError:
            pass
        return response.text[:200] if response.text else "Bad request"
