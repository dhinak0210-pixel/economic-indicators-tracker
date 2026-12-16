"""Configuration and indicator definitions for the Economic Indicators Tracker."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class IndicatorSpec:
    """Specification for a FRED economic indicator series."""

    series_id: str
    name: str
    description: str
    units: str
    native_frequency: str
    source: str = "FRED (Federal Reserve Bank of St. Louis)"
    category: str = "Macroeconomic"
    freshness_warn_days: int = 45
    freshness_error_days: int = 90
    max_abs_pct_change_warn: float = 25.0
    max_abs_diff_warn: float | None = None
    min_plausible: float | None = None
    max_plausible: float | None = None


INDICATORS: dict[str, IndicatorSpec] = {
    "FEDFUNDS": IndicatorSpec(
        series_id="FEDFUNDS",
        name="Federal Funds Rate",
        description="Federal Funds Effective Rate",
        units="Percent",
        native_frequency="Monthly",
        category="Interest Rates",
        freshness_warn_days=45,
        freshness_error_days=90,
        max_abs_pct_change_warn=100.0,
        max_abs_diff_warn=2.5,
        min_plausible=0.0,
        max_plausible=25.0,
    ),
    "DGS10": IndicatorSpec(
        series_id="DGS10",
        name="10-Year Treasury Yield",
        description="10-Year Treasury Constant Maturity Rate",
        units="Percent",
        native_frequency="Daily",
        category="Interest Rates",
        freshness_warn_days=7,
        freshness_error_days=21,
        max_abs_pct_change_warn=50.0,
        max_abs_diff_warn=1.5,
        min_plausible=0.0,
        max_plausible=25.0,
    ),
    "CPIAUCSL": IndicatorSpec(
        series_id="CPIAUCSL",
        name="Consumer Price Index",
        description="Consumer Price Index for All Urban Consumers: All Items in U.S. City Average",
        units="Index 1982-1984=100",
        native_frequency="Monthly",
        category="Inflation",
        freshness_warn_days=45,
        freshness_error_days=90,
        max_abs_pct_change_warn=5.0,
        min_plausible=10.0,
        max_plausible=1000.0,
    ),
    "DEXINUS": IndicatorSpec(
        series_id="DEXINUS",
        name="USD / INR Exchange Rate",
        description="Indian Rupees per US Dollar",
        units="INR per USD",
        native_frequency="Daily",
        category="Currencies",
        freshness_warn_days=10,
        freshness_error_days=25,
        max_abs_pct_change_warn=10.0,
        min_plausible=1.0,
        max_plausible=500.0,
    ),
    "DEXUSEU": IndicatorSpec(
        series_id="DEXUSEU",
        name="USD / EUR Exchange Rate",
        description="US Dollars per Euro",
        units="USD per EUR",
        native_frequency="Daily",
        category="Currencies",
        freshness_warn_days=10,
        freshness_error_days=25,
        max_abs_pct_change_warn=10.0,
        min_plausible=0.2,
        max_plausible=5.0,
    ),
    "UNRATE": IndicatorSpec(
        series_id="UNRATE",
        name="US Unemployment Rate",
        description="US Unemployment Rate",
        units="Percent",
        native_frequency="Monthly",
        category="Employment",
        freshness_warn_days=45,
        freshness_error_days=90,
        max_abs_pct_change_warn=100.0,
        max_abs_diff_warn=5.0,
        min_plausible=0.0,
        max_plausible=40.0,
    ),
    "GDP": IndicatorSpec(
        series_id="GDP",
        name="US Gross Domestic Product",
        description="US Gross Domestic Product (Nominal, SAAR)",
        units="Billions of Dollars",
        native_frequency="Quarterly",
        category="Output",
        freshness_warn_days=185,
        freshness_error_days=240,
        max_abs_pct_change_warn=20.0,
        min_plausible=100.0,
        max_plausible=100000.0,
    ),
}

DERIVED_INDICATORS: dict[str, dict[str, str]] = {
    "CPI_YOY_INFLATION": {
        "series_id": "CPI_YOY_INFLATION",
        "name": "CPI Year-over-Year Inflation",
        "description": (
            "Derived 12-month percentage change in CPIAUCSL: "
            "((Current CPI / CPI 12 months earlier) - 1) * 100"
        ),
        "units": "Percent",
        "native_frequency": "Monthly",
        "source": "Derived from FRED CPIAUCSL",
        "category": "Inflation",
    },
    "APPROX_REAL_POLICY_RATE": {
        "series_id": "APPROX_REAL_POLICY_RATE",
        "name": "Approximate Real Policy Rate",
        "description": (
            "Approximation calculated as Federal Funds Rate minus CPI Year-over-Year Inflation. "
            "Not an official real interest rate."
        ),
        "units": "Percent",
        "native_frequency": "Monthly",
        "source": "Derived (Approximation from FEDFUNDS and CPIAUCSL)",
        "category": "Interest Rates",
    },
}


@dataclass
class Settings:
    """Runtime settings for the ETL pipeline."""

    project_root: Path = field(default_factory=lambda: Path(__file__).resolve().parents[2])
    fred_api_key: str = ""
    fred_base_url: str = "https://api.stlouisfed.org/fred/series/observations"
    request_timeout_seconds: int = 30
    max_retries: int = 3
    backoff_factor: float = 1.5
    default_observation_start: str = "2000-01-01"
    incremental_overlap_days: int = 14
    page_limit: int = 10000

    @property
    def data_dir(self) -> Path:
        return self.project_root / "data"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"

    @property
    def metadata_dir(self) -> Path:
        return self.data_dir / "metadata"

    @property
    def sqlite_db_path(self) -> Path:
        return self.processed_dir / "economic_tracker.db"

    @property
    def powerbi_data_dir(self) -> Path:
        return self.project_root / "powerbi" / "data"

    @classmethod
    def from_env(cls, project_root: Path | None = None, require_api_key: bool = True) -> Settings:
        """Load settings from environment variables (and optional .env file)."""
        root = project_root or Path(__file__).resolve().parents[2]
        dotenv_path = root / ".env"
        if dotenv_path.exists():
            load_dotenv(dotenv_path=dotenv_path, override=False)

        api_key = os.environ.get("FRED_API_KEY", "").strip()
        if require_api_key and (not api_key or api_key == "your_fred_api_key_here"):
            raise ValueError(
                "FRED_API_KEY environment variable is missing or placeholder. "
                "Set FRED_API_KEY in your environment or .env file."
            )

        return cls(
            project_root=root,
            fred_api_key=api_key,
            request_timeout_seconds=int(os.environ.get("FRED_TIMEOUT_SECONDS", "30")),
            max_retries=int(os.environ.get("FRED_MAX_RETRIES", "3")),
            default_observation_start=os.environ.get("FRED_START_DATE", "2000-01-01"),
        )
