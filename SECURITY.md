# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `main` (1.0.x) | Yes |

## Security Architecture & Controls

This platform is a **public, read-only** macroeconomic dashboard with an automated backend ETL pipeline. It does **not** collect user credentials, store PII, or require end-user authentication.

### Secret Management
- `FRED_API_KEY` is read exclusively from environment variables (`os.environ["FRED_API_KEY"]` or local `.env` ignored by Git).
- `.env` is listed in `.gitignore`; only `.env.example` (containing a placeholder) is committed.
- `SecretRedactionFilter` in `src/economic_tracker/logging_config.py` masks `FRED_API_KEY` and `api_key=...` query parameters in all application logs.
- No API keys are ever written to `data/raw/`, `data/processed/`, `data/metadata/`, or `dashboard/` JavaScript.

### Network & Input Validation
- `FredClient` enforces `https://` for the FRED API endpoint and sets explicit request timeouts.
- All FRED observations are validated via Pydantic (`RawObservation`) before entering transformation.
- Output files are written atomically via `os.replace` to prevent partial/corrupted public artifacts.

### GitHub Actions Least Privilege
- `ci.yml` uses `contents: read`.
- `deploy-pages.yml` uses `contents: read`, `pages: write`, `id-token: write` and **never** receives `FRED_API_KEY`.
- `daily-etl.yml` uses `contents: write` only to commit updated `data/` artifacts.
- Third-party GitHub Actions are pinned to reviewed full 40-character commit SHAs.

## Security Checklist

- [x] `FRED_API_KEY` stored only in GitHub Secrets / local `.env`
- [x] `.env` excluded in `.gitignore`
- [x] Secret redaction active in structured logs
- [x] HTTPS enforced for FRED API requests
- [x] Request timeouts and retry limits configured
- [x] Dependency vulnerability scanning (`pip-audit`) in CI
- [x] GitHub Actions least-privilege `permissions` blocks
- [x] Third-party Actions pinned to full commit SHAs
- [x] Static dashboard contains zero credentials or direct FRED API calls

## Reporting a Vulnerability

If you discover a security issue, please open a private security advisory on GitHub or contact the repository maintainer directly rather than posting secrets or exploits in a public issue.
