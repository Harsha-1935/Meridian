# Validation guide

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

Start with a clean demo environment (unset private credentials). From the repository root, with Python 3.13 in a virtual environment:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

The top-level requirements include Streamlit for older regression tests, plus backend dependencies. To run only HTTP tests with the smaller installation: `python -m pip install -r backend/requirements.txt` then `python -m pytest -q tests/test_api.py`. SQLAlchemy tests use temporary databases. MiniLM tests skip if the optional runtime or weights are absent. To include real inference install `optional-model.txt` and run `python -m modules.semantic` from the root, then rerun pytest. No API key is needed.

```powershell
cd frontend
npm ci
npm test
npm run build
cd ..
```

Vitest with jsdom and React Testing Library covers public entry points, responsible use, empty states, score formatting, tags and the vocabulary editor. TypeScript type-check precedes the production Vite build.

## Browser integration

With a production build on port 8000 and the backend running in demo mode, use a second terminal at repository root:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/integration/browser.py
python tests/integration/upload.py
```

The first script writes synthetic screenshots to docs/images, downloads both exports and checks page errors and layout widths. The second checks required fields, template selection, multipart file choice/removal, analysis, profile and run deletion and a mobile form. Use `MERIDIAN_TEST_URL` only for a deployment you operate, with no trailing slash; warm up a sleeping instance first. These scripts assume the English UI and sample data. Never supply private records. They are separate from pytest. For deterministic backend parity compare `Rank`, `Score` and `Name` for the same job and document sequence through REST and directly through `modules.engine.screen`; `test_api_parity` does this.

## Manual checks

Verify a private local operator with the wrong key cannot read history, then use the correct key on synthetic files. Check missing model fallback, review corrections and expiry. Check source and database exclusions using `git status --short` and `git ls-files`. Read REPORT.md for actual execution results and gaps. Use DEPLOY.md for the separate public acceptance checklist.

## Account release

`python -m pytest -q` includes tests/test_auth.py. `npm test` in frontend includes src/auth.test.tsx. Run with no external operator or production environment flags. Account fixtures use temporary SQLAlchemy files and generated synthetic credentials.

For browser validation, build the frontend first. From the root in a clean local shell set `MERIDIAN_ORIGIN=http://127.0.0.1:8013`, `DATABASE_URL=sqlite:///auth_test.sqlite` (throwaway only), and `MERIDIAN_DEV_OUTBOX` to a new private absolute directory outside the repository. Run `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8013 --no-access-log`. In a second terminal with the same outbox path and Playwright installed run `python tests/integration/auth_browser.py`. The test exercises registration, redirect, password visibility, session restoration, screening, logout, remember-me, local MIME email delivery, reset and new-password sign-in at desktop and mobile widths. It consumes the test message and captures synthetic screenshots. Remove the throwaway database and mailbox after stopping the server. Never point this test at production.

## 3.0 reproduction

In a clean virtual environment install `python -m pip install -r requirements.txt` for the full suite including legacy tests, then `python -m pytest -q` from root. Optional model tests require the separately cached checksum-verified ONNX files; otherwise expect skips. `cd frontend && npm ci && npm test && npm run build`. Install `python -m pip install playwright` and `python -m playwright install chromium --only-shell`. From root run the disposable server described above on 8013 with custom uploads off. Set MERIDIAN_TEST_URL=http://127.0.0.1:8013 and MERIDIAN_DEV_OUTBOX to the same private external directory in the test shell. Run `python tests/integration/recruit.py`, `python tests/integration/auth_browser.py`, `python tests/integration/upload.py`, `python tests/integration/browser.py` sequentially. Repeat against a fresh local PostgreSQL database by changing DATABASE_URL on the test server. Delete test databases afterward. Results and limitations in V3.md.
