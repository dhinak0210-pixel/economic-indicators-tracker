"""Security tests: secret redaction, gitignore/env hygiene, and no hardcoded keys."""

from __future__ import annotations

import logging
from pathlib import Path

from economic_tracker.logging_config import SecretRedactionFilter

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_secret_redaction_filter_masks_api_key() -> None:
    secret = "super_secret_fred_key_998877"
    flt = SecretRedactionFilter(secrets=[secret])
    record = logging.LogRecord(
        name="economic_tracker.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Failed request to https://api.stlouisfed.org/fred/series/observations?api_key=%s&series_id=GDP",
        args=(secret,),
        exc_info=None,
    )
    flt.filter(record)
    formatted = record.getMessage()
    assert secret not in formatted
    assert "***REDACTED***" in formatted


def test_env_example_and_gitignore_configured() -> None:
    env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8").strip()
    assert env_example == "FRED_API_KEY=your_fred_api_key_here"

    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore.splitlines()


def test_no_hardcoded_fred_keys_in_source() -> None:
    src_dir = PROJECT_ROOT / "src"
    for py_file in src_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "fred_api_key = \"" not in content.lower()
        assert "api_key = \"" not in content.lower()
