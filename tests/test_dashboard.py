"""Tests for the static financial dashboard assets and security hygiene."""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"


def test_dashboard_files_exist() -> None:
    assert (DASHBOARD_DIR / "index.html").exists()
    assert (DASHBOARD_DIR / "css" / "styles.css").exists()
    assert (DASHBOARD_DIR / "js" / "data-loader.js").exists()
    assert (DASHBOARD_DIR / "js" / "charts.js").exists()
    assert (DASHBOARD_DIR / "js" / "app.js").exists()


def test_dashboard_uses_relative_paths_and_has_no_secrets() -> None:
    html = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="./css/styles.css"' in html
    assert 'src="./js/data-loader.js"' in html
    assert 'src="./js/charts.js"' in html
    assert 'src="./js/app.js"' in html
    assert "FRED" in html  # Source attribution

    for js_file in (DASHBOARD_DIR / "js").glob("*.js"):
        content = js_file.read_text(encoding="utf-8")
        assert "FRED_API_KEY" not in content
        assert "api.stlouisfed.org" not in content
        assert "api_key" not in content.lower()

    loader = (DASHBOARD_DIR / "js" / "data-loader.js").read_text(encoding="utf-8")
    assert 'const base = "./data"' in loader


def test_dashboard_responsive_media_queries_present() -> None:
    css = (DASHBOARD_DIR / "css" / "styles.css").read_text(encoding="utf-8")
    assert "@media (max-width: 960px)" in css
    assert "@media (max-width: 600px)" in css
