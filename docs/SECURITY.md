# Security Documentation

See the root [SECURITY.md](../SECURITY.md) for the full security policy, threat controls, and verification checklist.

## Key Security Boundaries

1. **ETL Boundary (`src/economic_tracker/fred_client.py`)**:
   - Holds `FRED_API_KEY` in memory during `daily-etl.yml` or local CLI execution.
   - Never writes `api_key` into `data/raw/*_raw.json`, logs, or exceptions.
2. **Public Static Boundary (`dashboard/` + `data/processed/` + `data/metadata/`)**:
   - Served over HTTPS via GitHub Pages.
   - Read-only static JSON/CSV/HTML/JS/CSS assets.
   - Zero backend database exposure, zero user login, zero API tokens.
