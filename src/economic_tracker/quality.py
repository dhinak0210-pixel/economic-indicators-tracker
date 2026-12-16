"""Data Quality Engine: 10 structured validation checks and quality scoring."""

from __future__ import annotations

from datetime import UTC, date, datetime

import numpy as np
import pandas as pd

from economic_tracker.config import INDICATORS, IndicatorSpec
from economic_tracker.models import (
    FreshnessStatus,
    IndicatorMetadata,
    QualityIssue,
    QualityReport,
    Severity,
)
from economic_tracker.transform import STANDARD_COLUMNS


def validate_dataset(
    df: pd.DataFrame,
    metadata: list[IndicatorMetadata],
    indicators: dict[str, IndicatorSpec] | None = None,
    reference_date: date | None = None,
) -> QualityReport:
    """Run all 10 data quality checks and compute a 0-100 quality score."""
    specs = indicators or INDICATORS
    issues: list[QualityIssue] = []
    checks_executed = 10

    # 1. Missing required columns
    missing_cols = [c for c in STANDARD_COLUMNS if c not in df.columns]
    if missing_cols:
        issues.append(
            QualityIssue(
                check_name="missing_required_columns",
                severity=Severity.ERROR,
                message=f"Dataset is missing required columns: {', '.join(missing_cols)}",
                details={"missing_columns": missing_cols},
            )
        )
        return _build_report(issues, checks_executed)

    # 8. Empty API / dataset response
    if df.empty:
        issues.append(
            QualityIssue(
                check_name="empty_dataset",
                severity=Severity.ERROR,
                message="Processed dataset contains zero observations.",
            )
        )
        return _build_report(issues, checks_executed)

    for series_id in specs:
        if df[df["series_id"] == series_id].empty:
            issues.append(
                QualityIssue(
                    check_name="empty_series_response",
                    severity=Severity.ERROR,
                    series_id=series_id,
                    message=f"No observations found for configured indicator {series_id}.",
                )
            )

    # 2. Invalid dates
    parsed_dates = pd.to_datetime(df["observation_date"], format="%Y-%m-%d", errors="coerce")
    invalid_date_mask = parsed_dates.isna()
    if invalid_date_mask.any():
        bad_count = int(invalid_date_mask.sum())
        issues.append(
            QualityIssue(
                check_name="invalid_dates",
                severity=Severity.ERROR,
                message=f"Found {bad_count} row(s) with invalid observation_date format.",
                details={"invalid_count": bad_count},
            )
        )

    # 3. Invalid numeric values (when is_missing is False)
    non_missing_mask = ~df["is_missing"].astype(bool)
    numeric_vals = pd.to_numeric(df["value"], errors="coerce")
    invalid_num_mask = non_missing_mask & (
        numeric_vals.isna() | ~np.isfinite(numeric_vals.fillna(0.0))
    )
    if invalid_num_mask.any():
        bad_num_count = int(invalid_num_mask.sum())
        issues.append(
            QualityIssue(
                check_name="invalid_numeric_values",
                severity=Severity.ERROR,
                message=(
                    f"Found {bad_num_count} non-missing row(s) with invalid or "
                    "non-finite numeric values."
                ),
                details={"invalid_count": bad_num_count},
            )
        )

    # 4. Duplicate observations
    dup_mask = df.duplicated(subset=["series_id", "observation_date"], keep=False)
    if dup_mask.any():
        dup_count = int(dup_mask.sum())
        dup_series = sorted(df.loc[dup_mask, "series_id"].astype(str).unique().tolist())
        issues.append(
            QualityIssue(
                check_name="duplicate_observations",
                severity=Severity.ERROR,
                message=f"Detected {dup_count} duplicate (series_id, observation_date) rows.",
                details={"duplicate_rows": dup_count, "series_ids": dup_series},
            )
        )

    # 5. Missing observations ('.' in FRED)
    for series_id in specs:
        sub = df[df["series_id"] == series_id]
        if sub.empty:
            continue
        missing_count = int(sub["is_missing"].astype(bool).sum())
        total_count = len(sub)
        if missing_count > 0:
            ratio = missing_count / total_count
            sev = Severity.WARNING if ratio > 0.15 else Severity.INFO
            issues.append(
                QualityIssue(
                    check_name="missing_observations",
                    severity=sev,
                    series_id=series_id,
                    message=(
                        f"{series_id} has {missing_count}/{total_count} missing observations "
                        f"({ratio * 100:.1f}%)."
                    ),
                    details={"missing_count": missing_count, "total_count": total_count},
                )
            )

    # 6. Unexpected observation frequency (respecting weekends/holidays for Daily series)
    for series_id, spec in specs.items():
        sub = df[(df["series_id"] == series_id) & (~invalid_date_mask)].copy()
        if len(sub) < 2:
            continue
        dates = pd.to_datetime(sub["observation_date"]).sort_values()
        diffs = dates.diff().dropna().dt.days
        if diffs.empty:
            continue
        max_gap = int(diffs.max())
        freq = spec.native_frequency.lower()
        # Daily series naturally have 3-day (weekend) and 4-5 day (holiday weekend) gaps
        if freq == "daily":
            threshold = 7
        elif freq == "monthly":
            threshold = 45
        elif freq == "quarterly":
            threshold = 125
        else:
            threshold = 400

        if max_gap > threshold:
            issues.append(
                QualityIssue(
                    check_name="unexpected_observation_frequency",
                    severity=Severity.WARNING,
                    series_id=series_id,
                    message=(
                        f"{series_id} ({spec.native_frequency}) has a max gap of {max_gap} days "
                        f"(threshold: {threshold} days)."
                    ),
                    details={"max_gap_days": max_gap, "threshold_days": threshold},
                )
            )

    # 7. Unexpected large value changes & out-of-plausible bounds
    for series_id, spec in specs.items():
        sub = df[(df["series_id"] == series_id) & (~df["is_missing"].astype(bool))].copy()
        if sub.empty:
            continue
        sub = sub.sort_values("observation_date")
        vals = pd.to_numeric(sub["value"], errors="coerce").dropna()
        if vals.empty:
            continue

        if spec.min_plausible is not None and (vals < spec.min_plausible).any():
            issues.append(
                QualityIssue(
                    check_name="unexpected_value_range",
                    severity=Severity.ERROR,
                    series_id=series_id,
                    message=(
                        f"{series_id} contains values below plausible minimum "
                        f"({spec.min_plausible})."
                    ),
                    details={
                        "min_observed": float(vals.min()),
                        "min_plausible": spec.min_plausible,
                    },
                )
            )
        if spec.max_plausible is not None and (vals > spec.max_plausible).any():
            issues.append(
                QualityIssue(
                    check_name="unexpected_value_range",
                    severity=Severity.ERROR,
                    series_id=series_id,
                    message=(
                        f"{series_id} contains values above plausible maximum "
                        f"({spec.max_plausible})."
                    ),
                    details={
                        "max_observed": float(vals.max()),
                        "max_plausible": spec.max_plausible,
                    },
                )
            )

        if len(vals) >= 2:
            abs_diffs = vals.diff().abs().dropna()
            if spec.max_abs_diff_warn is not None and (abs_diffs > spec.max_abs_diff_warn).any():
                max_jump = float(abs_diffs.max())
                issues.append(
                    QualityIssue(
                        check_name="unexpected_large_value_change",
                        severity=Severity.WARNING,
                        series_id=series_id,
                        message=(
                            f"{series_id} had a single-period absolute change of {max_jump:.2f} "
                            f"(warn threshold: {spec.max_abs_diff_warn})."
                        ),
                        details={"max_abs_diff": max_jump},
                    )
                )
            else:
                prev_nonzero = vals.shift(1).replace(0, np.nan)
                pct_changes = ((vals - prev_nonzero).abs() / prev_nonzero.abs() * 100.0).dropna()
                if not pct_changes.empty and (pct_changes > spec.max_abs_pct_change_warn).any():
                    max_pct = float(pct_changes.max())
                    issues.append(
                        QualityIssue(
                            check_name="unexpected_large_value_change",
                            severity=Severity.WARNING,
                            series_id=series_id,
                            message=(
                                f"{series_id} had a single-period change of {max_pct:.2f}% "
                                f"(warn threshold: {spec.max_abs_pct_change_warn}%)."
                            ),
                            details={"max_pct_change": max_pct},
                        )
                    )

    # 9. Stale observations
    _ = reference_date  # Metadata already reflects reference_date when built
    for meta in metadata:
        if meta.is_derived:
            continue
        if meta.data_freshness_status == FreshnessStatus.STALE_ERROR:
            issues.append(
                QualityIssue(
                    check_name="stale_observations",
                    severity=Severity.ERROR,
                    series_id=meta.series_id,
                    message=(
                        f"{meta.series_id} is severely stale "
                        f"(last observation: {meta.last_available_observation_date})."
                    ),
                )
            )
        elif meta.data_freshness_status == FreshnessStatus.STALE_WARNING:
            issues.append(
                QualityIssue(
                    check_name="stale_observations",
                    severity=Severity.WARNING,
                    series_id=meta.series_id,
                    message=(
                        f"{meta.series_id} observation is approaching staleness "
                        f"(last observation: {meta.last_available_observation_date})."
                    ),
                )
            )

    # 10. Invalid calculated metrics
    cpi_non_missing = df[(df["series_id"] == "CPIAUCSL") & (~df["is_missing"].astype(bool))]
    yoy_df = df[(df["series_id"] == "CPI_YOY_INFLATION") & (~df["is_missing"].astype(bool))]
    if len(cpi_non_missing) >= 13 and yoy_df.empty:
        issues.append(
            QualityIssue(
                check_name="invalid_calculated_metrics",
                severity=Severity.ERROR,
                series_id="CPI_YOY_INFLATION",
                message="CPIAUCSL has >=13 months of data but CPI_YOY_INFLATION was not computed.",
            )
        )

    real_df = df[(df["series_id"] == "APPROX_REAL_POLICY_RATE") & (~df["is_missing"].astype(bool))]
    fed_df = df[(df["series_id"] == "FEDFUNDS") & (~df["is_missing"].astype(bool))]
    if not yoy_df.empty and not fed_df.empty and not real_df.empty:
        latest_real = real_df.sort_values("observation_date").iloc[-1]
        obs_ym = str(latest_real["observation_date"])[:7]
        fed_match = fed_df[fed_df["observation_date"].astype(str).str.startswith(obs_ym)]
        yoy_match = yoy_df[yoy_df["observation_date"].astype(str).str.startswith(obs_ym)]
        if not fed_match.empty and not yoy_match.empty:
            expected = float(fed_match.iloc[-1]["value"]) - float(yoy_match.iloc[-1]["value"])
            actual = float(latest_real["value"])
            if abs(expected - actual) > 1e-3:
                issues.append(
                    QualityIssue(
                        check_name="invalid_calculated_metrics",
                        severity=Severity.ERROR,
                        series_id="APPROX_REAL_POLICY_RATE",
                        message=(
                            "APPROX_REAL_POLICY_RATE does not match "
                            "FEDFUNDS - CPI_YOY_INFLATION."
                        ),
                        details={"expected": expected, "actual": actual},
                    )
                )

    return _build_report(issues, checks_executed)


def _build_report(issues: list[QualityIssue], total_checks: int) -> QualityReport:
    error_count = sum(1 for i in issues if i.severity == Severity.ERROR)
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    info_count = sum(1 for i in issues if i.severity == Severity.INFO)

    score = max(0.0, min(100.0, 100.0 - (error_count * 15.0) - (warning_count * 4.0)))
    if error_count > 0:
        status = "FAIL"
    elif warning_count > 0:
        status = "WARN"
    else:
        status = "PASS"

    return QualityReport(
        generated_at=datetime.now(UTC),
        overall_status=status,
        quality_score=round(score, 2),
        total_checks=total_checks,
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        issues=issues,
    )
