# Meridian 3.0 release report · 18 December 2026

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

Migrated the existing Python intelligence layer in place. The new production entry point is backend.main:app. Streamlit remains a compatibility harness, not the deployment target. No private 1.x records were imported. The synthetic preview is generated via the same parser and scoring path, not manually assigned scores.

## Observed locally, Linux, Python 3.13.18, Node 20.20.2

- `python -m pytest -q`: **61 passed**, including original engine, real MiniLM and simulated unavailable/invalid model, database, UI regression, HTTP, cross-workspace isolation, role and profile deletion, exports, CORS, mixed invalid/oversize private files and core/API score parity. One upstream Starlette TestClient deprecation warning about an AnyIO alias.
- `npm test`: **6 passed**. `npm run build`: TypeScript and Vite production build succeeded.
- Playwright Chromium against same-origin FastAPI with compiled React assets: landing, sample review, actual multipart upload, rankings, profile, two-candidate comparison, skill gaps, dashboard, settings save, history, CSV and XLSX downloads, profile deletion, screening deletion, desktop and mobile checks. Only synthetic samples. Screenshots in docs/images. A first export selector matched an unrelated dropdown option; corrected to target the button and reran successfully.
- Optional weights are not packaged. No paid service, card or external inference provider was used. No GitHub remote or authenticated Render console was available. Deployment files are prepared, not evidence of deployment.

## Not validated

Native Windows, container image execution, actual PostgreSQL, public URL, hosted logs, high concurrency, accessibility audit, penetration test, fairness certification and hiring outcomes. The system is a bounded small-batch review tool, not a durable job queue or enterprise ATS. Profile parsing may miss evidence; check scanned documents separately. Session expiration is access-based with cleanup on writes. Read PRIVACY.md before use.

Final recheck: running pytest and both Chromium flows simultaneously in the sandbox exceeded short browser click timeouts. Browser scripts now allow 20 seconds and wait for relevant content before screenshots. Both final scripts passed separately; this is not a concurrency benchmark. Last downloads: CSV 2,121 bytes and XLSX 6,701 bytes.

## Authentication release validation · 18 December 2026

- Python: 75 passed (including the original 61), one existing upstream TestClient deprecation warning. Added password, validation, recovery, expiry, CSRF, throttling, secure cookie, user/attachment ownership and demo separation tests.
- Vitest: 12 passed across 2 files. TypeScript + Vite production build succeeded. The new auth controls are integrated into the existing React client, not a separate service.
- Chromium: login, registration, authenticated screening, session restoration, logout, remembered login and development-mailbox recovery followed by sign-in with the new password succeeded. Mobile login and signup width checks passed. The original upload and demo browser workflows also passed. An initial logout-notice race was fixed and the flow rerun.
- New files: backend/auth.py, frontend/src/Auth.tsx, auth.css, motionFeatures.ts, auth.test.tsx, tests/test_auth.py, tests/integration/auth_browser.py, AUTHENTICATION.md, docs/images authentication screenshots. Modified shared database, server middleware, routes, service access policy, React API client, router, navigation, workspace links, dependencies, environment example, documentation and demo screenshots. NLP modules unchanged.
- No real SMTP provider, external inbox, hosted PostgreSQL, native Windows, Docker runtime or public deployment was tested. Account registration does not require ownership verification; the verified flag is set by successful recovery. No MFA, distributed rate limit, durable email retry queue or role administration. The app uses one process and a trusted deployment boundary. No paid service used.
