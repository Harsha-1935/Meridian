# Development and operation

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

Use the two PowerShell terminals in README.md. On macOS/Linux substitute `python3.13 -m venv venv` and `venv/bin/python`. In a trusted PowerShell session you can alternatively activate `backend\venv\Scripts\Activate.ps1` then use `uvicorn main:app --reload` in backend. Python dependencies are pinned in backend/requirements.txt, JavaScript in frontend/package-lock.json. `npm install` is also supported; prefer `npm ci` for reproducibility. `.env.example` documents process variables. There is no automatic `.env` loader. Do not prefix secrets with VITE_.

## Account setup and authorized local uploads

See [AUTHENTICATION.md](AUTHENTICATION.md). Registered accounts use HTTP-only sessions. For private local testing, before starting the API from `backend`, set `$env:MERIDIAN_ALLOW_UPLOADS='1'`. Bind to `127.0.0.1` only. This allows all registered users on that installation to upload custom files. Keep the old `MERIDIAN_PRIVATE_KEY` unset. Sign in and use `/app/screening/new`, not the synthetic demo. For recovery without an SMTP account use an isolated development outbox outside the repository.

## Optional inference

From backend with the venv created, install and cache the verified model once while online:

```powershell
.\venv\Scripts\python.exe -m pip install -r ..\optional-model.txt
$env:MERIDIAN_MODEL_DIR = (Join-Path $PWD '.cache\minilm')
Push-Location ..
.\backend\venv\Scripts\python.exe -m modules.semantic
Pop-Location
```

Launch the private API in the same shell. Settings → MiniLM share → e.g. 40 → Save settings. Confirm the reported method on a **new** run. The checksum, tokenizer and quantized CPU checkpoint are defined in modules/semantic.py. Assets are excluded from Git. When unavailable, missing or invalid output causes batch-level TF-IDF fallback. No model is downloaded at app startup. For an offline demo build the frontend once, keep the venv and serve FastAPI directly. Swagger UI at /api/docs may require internet for its web assets; the JSON schema is local.

## Database choice

No server database required. Default account and demo database: `demo.sqlite`; use DATABASE_URL to select another file. For a PostgreSQL instance you already control at no cost, set `DATABASE_URL` in the backend environment to a PostgreSQL SQLAlchemy URL (`postgresql+psycopg://...`), use proper TLS for network connections and a least-privilege role with table creation rights on first run. No Supabase account, service or credentials are included. PostgreSQL has not been live-tested. Do not use a paid database. Use one API process per local installation.

## Troubleshooting

- `ModuleNotFoundError`: verify the interpreter and run pip with that interpreter. Start from backend with `main:app`, or from root with `backend.main:app`.
- Port 8000 shows a build message: open 5173 during development or run `npm run build` from frontend. Use Node 22 LTS. The server only serves `frontend/dist`.
- Connection failure: confirm `/api/health`, ensure Vite's proxy target matches the backend port and restart both processes after configuration changes.
- 401 or empty history: verify private vs demo mode, cookie policy, working directory and expiry. Separate demo tabs can be isolated; start a fresh browser context if needed.
- 422: inspect labelled requirements, catalog aliases, duplicate filenames and file size. Only exact sample files are accepted by public demo. For image scans perform local OCR first.
- A draft expires after 15 minutes. Return to uploads and re-extract. A closed request does not guarantee cancellation; check history before retrying.
