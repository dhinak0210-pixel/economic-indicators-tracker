"""Storage layer: atomic CSV/JSON writers and idempotent SQLite persistence."""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from economic_tracker.config import Settings
from economic_tracker.models import IndicatorMetadata, PipelineStatus, QualityReport
from economic_tracker.transform import STANDARD_COLUMNS

logger = logging.getLogger("economic_tracker.storage")


def _atomic_write_text(target_path: Path, content: str) -> None:
    """Atomically write text content to target_path using os.replace."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target_path.name}.",
        suffix=".tmp",
        dir=str(target_path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def init_sqlite_db(db_path: Path) -> None:
    """Initialize SQLite schema with idempotent primary keys."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS observations (
                series_id TEXT NOT NULL,
                indicator_name TEXT NOT NULL,
                description TEXT NOT NULL,
                observation_date TEXT NOT NULL,
                value REAL,
                units TEXT NOT NULL,
                native_frequency TEXT NOT NULL,
                source TEXT NOT NULL,
                retrieval_timestamp TEXT NOT NULL,
                is_missing INTEGER NOT NULL DEFAULT 0,
                is_derived INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (series_id, observation_date)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_observations_date
            ON observations (observation_date)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                duration_seconds REAL NOT NULL,
                total_records INTEGER NOT NULL,
                quality_score REAL
            )
            """
        )
        conn.commit()


def upsert_observations_sqlite(db_path: Path, df: pd.DataFrame) -> int:
    """Idempotently upsert observations into SQLite."""
    init_sqlite_db(db_path)
    if df.empty:
        return 0

    records = [
        (
            str(row["series_id"]),
            str(row["indicator_name"]),
            str(row["description"]),
            str(row["observation_date"]),
            None if pd.isna(row["value"]) else float(row["value"]),
            str(row["units"]),
            str(row["native_frequency"]),
            str(row["source"]),
            str(row["retrieval_timestamp"]),
            int(bool(row["is_missing"])),
            int(bool(row["is_derived"])),
        )
        for _, row in df.iterrows()
    ]

    with contextlib.closing(sqlite3.connect(db_path)) as conn, conn:
        conn.executemany(
            """
            INSERT INTO observations (
                series_id, indicator_name, description, observation_date,
                value, units, native_frequency, source,
                retrieval_timestamp, is_missing, is_derived
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(series_id, observation_date) DO UPDATE SET
                indicator_name = excluded.indicator_name,
                description = excluded.description,
                value = excluded.value,
                units = excluded.units,
                native_frequency = excluded.native_frequency,
                source = excluded.source,
                retrieval_timestamp = excluded.retrieval_timestamp,
                is_missing = excluded.is_missing,
                is_derived = excluded.is_derived
            """,
            records,
        )
        conn.commit()
    return len(records)


def get_latest_observation_dates(db_path: Path) -> dict[str, date | None]:
    """Return latest observation_date per non-derived series from SQLite."""
    if not db_path.exists():
        return {}
    init_sqlite_db(db_path)
    with contextlib.closing(sqlite3.connect(db_path)) as conn, conn:
        rows = conn.execute(
            """
            SELECT series_id, MAX(observation_date)
            FROM observations
            WHERE is_derived = 0
            GROUP BY series_id
            """
        ).fetchall()

    result: dict[str, date | None] = {}
    for series_id, max_date_str in rows:
        if max_date_str:
            result[str(series_id)] = datetime.strptime(str(max_date_str), "%Y-%m-%d").date()
        else:
            result[str(series_id)] = None
    return result


def load_observations_from_sqlite(db_path: Path, include_derived: bool = True) -> pd.DataFrame:
    """Load stored observations from SQLite as a normalized DataFrame."""
    if not db_path.exists():
        return pd.DataFrame(columns=STANDARD_COLUMNS)
    init_sqlite_db(db_path)
    query = "SELECT * FROM observations"
    if not include_derived:
        query += " WHERE is_derived = 0"
    query += " ORDER BY series_id ASC, observation_date ASC"

    with contextlib.closing(sqlite3.connect(db_path)) as conn, conn:
        df = pd.read_sql_query(query, conn)

    if df.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    df["is_missing"] = df["is_missing"].astype(bool)
    df["is_derived"] = df["is_derived"].astype(bool)
    return df[STANDARD_COLUMNS]


def record_pipeline_run_sqlite(db_path: Path, status: PipelineStatus) -> None:
    """Persist pipeline execution record into SQLite."""
    init_sqlite_db(db_path)
    with contextlib.closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO pipeline_runs (
                run_id, status, started_at, completed_at,
                duration_seconds, total_records, quality_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                status.run_id,
                status.status,
                status.started_at.isoformat(),
                status.completed_at.isoformat(),
                status.duration_seconds,
                status.total_records,
                status.quality_score,
            ),
        )
        conn.commit()


def write_economic_data_csv(csv_path: Path, df: pd.DataFrame) -> None:
    """Atomically write processed economic observations to CSV."""
    csv_text = df[STANDARD_COLUMNS].to_csv(index=False)
    _atomic_write_text(csv_path, csv_text)


def write_economic_data_json(
    json_path: Path,
    df: pd.DataFrame,
    generated_at: datetime,
) -> None:
    """Atomically write dashboard-ready economic_data.json (strictly valid JSON, no NaN)."""
    series_map: dict[str, list[dict[str, Any]]] = {}
    records: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        val = None if pd.isna(row["value"]) else float(row["value"])
        sid = str(row["series_id"])
        obs_date = str(row["observation_date"])
        is_missing = bool(row["is_missing"])

        series_map.setdefault(sid, []).append(
            {
                "date": obs_date,
                "value": val,
                "is_missing": is_missing,
            }
        )
        records.append(
            {
                "series_id": sid,
                "indicator_name": str(row["indicator_name"]),
                "observation_date": obs_date,
                "value": val,
                "units": str(row["units"]),
                "native_frequency": str(row["native_frequency"]),
                "is_missing": is_missing,
                "is_derived": bool(row["is_derived"]),
            }
        )

    payload = {
        "generated_at": generated_at.isoformat(),
        "record_count": len(records),
        "series_count": len(series_map),
        "series": series_map,
        "observations": records,
    }
    _atomic_write_text(json_path, json.dumps(payload, indent=2) + "\n")


def write_dashboard_series_json(
    json_path: Path,
    df: pd.DataFrame,
    generated_at: datetime,
) -> None:
    """Atomically write compact series-only JSON for fast web dashboard loading.

    Encodes each observation as [observation_date, value] (null for missing) with
    no redundant observation arrays or whitespace, cutting payload size by >90%.
    """
    series_map: dict[str, list[list[Any]]] = {}
    for _, row in df.iterrows():
        val = None if pd.isna(row["value"]) else float(row["value"])
        sid = str(row["series_id"])
        obs_date = str(row["observation_date"])
        series_map.setdefault(sid, []).append([obs_date, val])

    payload = {
        "generated_at": generated_at.isoformat(),
        "record_count": int(len(df)),
        "series_count": len(series_map),
        "series": series_map,
    }
    _atomic_write_text(json_path, json.dumps(payload, separators=(",", ":")))


def write_indicators_metadata_json(
    path: Path,
    metadata: list[IndicatorMetadata],
    generated_at: datetime,
) -> None:
    """Atomically write indicators_metadata.json."""
    payload = {
        "generated_at": generated_at.isoformat(),
        "indicator_count": len(metadata),
        "indicators": [m.model_dump(mode="json") for m in metadata],
    }
    _atomic_write_text(path, json.dumps(payload, indent=2) + "\n")


def write_quality_report_json(path: Path, report: QualityReport) -> None:
    """Atomically write quality_report.json."""
    _atomic_write_text(path, json.dumps(report.model_dump(mode="json"), indent=2) + "\n")


def write_pipeline_status_json(path: Path, status: PipelineStatus) -> None:
    """Atomically write pipeline_status.json."""
    _atomic_write_text(path, json.dumps(status.model_dump(mode="json"), indent=2) + "\n")


def load_previous_last_successful_run(settings: Settings) -> datetime | None:
    """Read last_successful_run from existing pipeline_status.json if present."""
    status_path = settings.metadata_dir / "pipeline_status.json"
    if not status_path.exists():
        return None
    try:
        data = json.loads(status_path.read_text(encoding="utf-8"))
        ts = data.get("last_successful_run")
        if ts:
            return datetime.fromisoformat(str(ts))
    except Exception:
        logger.warning("Could not parse existing pipeline_status.json for last_successful_run")
    return None
