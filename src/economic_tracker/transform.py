"""Transformation layer: normalization, derived metrics, and metadata generation."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd

from economic_tracker.config import DERIVED_INDICATORS, INDICATORS, IndicatorSpec
from economic_tracker.models import (
    FreshnessStatus,
    IndicatorMetadata,
    RawObservation,
)

logger = logging.getLogger("economic_tracker.transform")

STANDARD_COLUMNS = [
    "series_id",
    "indicator_name",
    "description",
    "observation_date",
    "value",
    "units",
    "native_frequency",
    "source",
    "retrieval_timestamp",
    "is_missing",
    "is_derived",
]


def parse_fred_numeric(raw_value: str | float | int | None) -> float | None:
    """Convert a FRED observation value string to float, preserving missing ('.') as None."""
    if raw_value is None:
        return None
    if isinstance(raw_value, (int, float)):
        if np.isnan(raw_value) or np.isinf(raw_value):
            return None
        return float(raw_value)
    text = str(raw_value).strip()
    if text in ("", ".", "NA", "N/A", "null", "None", "nan", "NaN"):
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    if np.isnan(val) or np.isinf(val):
        return None
    return val


def normalize_series_observations(
    series_id: str,
    raw_observations: list[RawObservation],
    spec: IndicatorSpec,
    retrieval_timestamp: datetime,
) -> pd.DataFrame:
    """Parse, clean, deduplicate, and sort raw observations for one FRED series."""
    if not raw_observations:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    rows: list[dict[str, object]] = []
    ts_iso = retrieval_timestamp.isoformat()

    for obs in raw_observations:
        try:
            parsed_date = datetime.strptime(obs.date, "%Y-%m-%d").date()
        except ValueError:
            logger.warning("Skipping invalid date %r for %s", obs.date, series_id)
            continue

        numeric_val = parse_fred_numeric(obs.value)
        rows.append(
            {
                "series_id": series_id,
                "indicator_name": spec.name,
                "description": spec.description,
                "observation_date": parsed_date.isoformat(),
                "value": numeric_val,
                "units": spec.units,
                "native_frequency": spec.native_frequency,
                "source": spec.source,
                "retrieval_timestamp": ts_iso,
                "is_missing": numeric_val is None,
                "is_derived": False,
            }
        )

    if not rows:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    df = pd.DataFrame(rows, columns=STANDARD_COLUMNS)
    # Deduplicate by (series_id, observation_date), keeping latest entry
    df = df.drop_duplicates(subset=["series_id", "observation_date"], keep="last")
    df = df.sort_values(by=["series_id", "observation_date"], ascending=True).reset_index(drop=True)
    return df


def calculate_cpi_yoy_inflation(
    df: pd.DataFrame,
    retrieval_timestamp: datetime,
) -> pd.DataFrame:
    """Calculate CPI Year-over-Year inflation: ((Current CPI / CPI 12 months earlier) - 1) * 100."""
    cpi_df = df[(df["series_id"] == "CPIAUCSL") & (~df["is_missing"])].copy()
    if cpi_df.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    cpi_df["dt"] = pd.to_datetime(cpi_df["observation_date"])
    cpi_df["ym_key"] = cpi_df["dt"].dt.to_period("M")

    # Map (Year, Month) -> CPI value for exact 12-month-ago lookup
    cpi_lookup: dict[pd.Period, float] = {
        row["ym_key"]: float(row["value"]) for _, row in cpi_df.iterrows()
    }

    meta = DERIVED_INDICATORS["CPI_YOY_INFLATION"]
    ts_iso = retrieval_timestamp.isoformat()
    rows: list[dict[str, object]] = []

    for _, row in cpi_df.sort_values("dt").iterrows():
        current_period: pd.Period = row["ym_key"]
        prev_period = current_period - 12
        prev_cpi = cpi_lookup.get(prev_period)
        curr_cpi = float(row["value"])

        if prev_cpi is None or prev_cpi <= 0:
            continue

        yoy_inflation = round(((curr_cpi / prev_cpi) - 1.0) * 100.0, 4)
        rows.append(
            {
                "series_id": meta["series_id"],
                "indicator_name": meta["name"],
                "description": meta["description"],
                "observation_date": row["observation_date"],
                "value": yoy_inflation,
                "units": meta["units"],
                "native_frequency": meta["native_frequency"],
                "source": meta["source"],
                "retrieval_timestamp": ts_iso,
                "is_missing": False,
                "is_derived": True,
            }
        )

    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def calculate_approx_real_policy_rate(
    df: pd.DataFrame,
    cpi_yoy_df: pd.DataFrame,
    retrieval_timestamp: datetime,
) -> pd.DataFrame:
    """Calculate approximate real policy rate: Federal Funds Rate - CPI YoY Inflation.

    Clearly labeled as an approximation, not an official real interest rate.
    """
    if cpi_yoy_df.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    fed_df = df[(df["series_id"] == "FEDFUNDS") & (~df["is_missing"])].copy()
    if fed_df.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    fed_df["ym_key"] = pd.to_datetime(fed_df["observation_date"]).dt.to_period("M")
    cpi_yoy = cpi_yoy_df.copy()
    cpi_yoy["ym_key"] = pd.to_datetime(cpi_yoy["observation_date"]).dt.to_period("M")

    cpi_lookup: dict[pd.Period, float] = {
        row["ym_key"]: float(row["value"]) for _, row in cpi_yoy.iterrows()
    }

    meta = DERIVED_INDICATORS["APPROX_REAL_POLICY_RATE"]
    ts_iso = retrieval_timestamp.isoformat()
    rows: list[dict[str, object]] = []

    for _, row in fed_df.sort_values("observation_date").iterrows():
        period: pd.Period = row["ym_key"]
        inflation_val = cpi_lookup.get(period)
        if inflation_val is None:
            continue

        fed_rate = float(row["value"])
        approx_real = round(fed_rate - inflation_val, 4)
        rows.append(
            {
                "series_id": meta["series_id"],
                "indicator_name": meta["name"],
                "description": meta["description"],
                "observation_date": row["observation_date"],
                "value": approx_real,
                "units": meta["units"],
                "native_frequency": meta["native_frequency"],
                "source": meta["source"],
                "retrieval_timestamp": ts_iso,
                "is_missing": False,
                "is_derived": True,
            }
        )

    return pd.DataFrame(rows, columns=STANDARD_COLUMNS)


def compute_freshness_status(
    last_obs_date: date | None,
    warn_days: int,
    error_days: int,
    reference_date: date | None = None,
) -> FreshnessStatus:
    """Classify indicator freshness respecting native publication cadence."""
    if last_obs_date is None:
        return FreshnessStatus.UNKNOWN
    ref = reference_date or datetime.now(UTC).date()
    age_days = (ref - last_obs_date).days
    if age_days > error_days:
        return FreshnessStatus.STALE_ERROR
    if age_days > warn_days:
        return FreshnessStatus.STALE_WARNING
    return FreshnessStatus.FRESH


def transform_dataset(
    base_df: pd.DataFrame,
    retrieval_timestamp: datetime,
    reference_date: date | None = None,
) -> tuple[pd.DataFrame, list[IndicatorMetadata]]:
    """Compute derived metrics, merge, sort, and build metadata for all indicators."""
    if base_df.empty:
        empty_df = pd.DataFrame(columns=STANDARD_COLUMNS)
        return empty_df, []

    # Ensure base_df only contains non-derived series before recomputing derived metrics
    clean_base = base_df[~base_df["is_derived"]].copy()
    clean_base = clean_base.drop_duplicates(
        subset=["series_id", "observation_date"], keep="last"
    )

    cpi_yoy_df = calculate_cpi_yoy_inflation(clean_base, retrieval_timestamp)
    real_rate_df = calculate_approx_real_policy_rate(clean_base, cpi_yoy_df, retrieval_timestamp)

    frames = [f for f in (clean_base, cpi_yoy_df, real_rate_df) if not f.empty]
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.drop_duplicates(
        subset=["series_id", "observation_date"], keep="last"
    )
    combined = combined.sort_values(
        by=["series_id", "observation_date"], ascending=True
    ).reset_index(drop=True)

    metadata_list = build_indicators_metadata(
        combined, retrieval_timestamp=retrieval_timestamp, reference_date=reference_date
    )
    return combined, metadata_list


def build_indicators_metadata(
    df: pd.DataFrame,
    retrieval_timestamp: datetime,
    reference_date: date | None = None,
) -> list[IndicatorMetadata]:
    """Generate per-indicator metadata including latest values and freshness status."""
    metadata_items: list[IndicatorMetadata] = []

    all_series_order = [*INDICATORS.keys(), *DERIVED_INDICATORS.keys()]
    for series_id in all_series_order:
        sub = df[df["series_id"] == series_id].sort_values("observation_date")
        non_missing = sub[~sub["is_missing"]]

        if series_id in INDICATORS:
            spec = INDICATORS[series_id]
            name = spec.name
            desc = spec.description
            units = spec.units
            freq = spec.native_frequency
            source = spec.source
            category = spec.category
            warn_days = spec.freshness_warn_days
            error_days = spec.freshness_error_days
            is_derived = False
        else:
            dmeta = DERIVED_INDICATORS[series_id]
            name = dmeta["name"]
            desc = dmeta["description"]
            units = dmeta["units"]
            freq = dmeta["native_frequency"]
            source = dmeta["source"]
            category = dmeta["category"]
            warn_days = 45
            error_days = 90
            is_derived = True

        last_obs_date: date | None = None
        latest_val: float | None = None
        prev_val: float | None = None

        if not non_missing.empty:
            last_row = non_missing.iloc[-1]
            last_obs_date = datetime.strptime(str(last_row["observation_date"]), "%Y-%m-%d").date()
            latest_val = float(last_row["value"])
            if len(non_missing) >= 2:
                prev_val = float(non_missing.iloc[-2]["value"])

        freshness = compute_freshness_status(
            last_obs_date=last_obs_date,
            warn_days=warn_days,
            error_days=error_days,
            reference_date=reference_date,
        )

        metadata_items.append(
            IndicatorMetadata(
                series_id=series_id,
                indicator_name=name,
                description=desc,
                units=units,
                native_frequency=freq,
                source=source,
                category=category,
                retrieval_timestamp=retrieval_timestamp,
                last_available_observation_date=last_obs_date,
                latest_value=latest_val,
                previous_value=prev_val,
                record_count=int(len(sub)),
                missing_count=int(sub["is_missing"].sum()) if not sub.empty else 0,
                data_freshness_status=freshness,
                is_derived=is_derived,
            )
        )

    return metadata_items
