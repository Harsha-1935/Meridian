# Meridian 3.0 · Recruitment intelligence

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

**Find the right talent. Faster.** An internship-developed decision-support project that turns PDF and DOCX resumes into a reviewable, role-specific evidence report. No external inference API. It does not make hiring decisions.

## Accounts and sign-in

Open `/register` to create a user-specific workspace or `/login` to sign in. All `/app/*` pages require a server session. The separate **Explore demo** and **Start screening** links enter synthetic `/demo/*` routes. To work in your account, sign in and choose **New screening** inside the workspace. See [authentication setup](AUTHENTICATION.md) for database migration, HTTPS, sessions, local mail testing and SMTP. Do not use a real password on an ephemeral demo.

## Try it

Open **Explore demo → Extract & review → Analyze resumes** to run the original Python pipeline on three synthetic files. Or open **Start screening**, search 62 job templates, verify the required and preferred lists, and choose the sample set. Open a name to see the contribution of every component. Check two rows to compare. Use Settings to change weights or the skill dictionary for future runs.

## Screenshots

![Registered insights](docs/images/Insights.png)
![Recruitment board](docs/images/Pipeline.png)

![Login](docs/images/Login.png)
![Registration](docs/images/Registration.png)
![Landing](docs/images/Landing.png)
![Workspace](docs/images/Dashboard.png)
![Evidence](docs/images/Profile.png)

## Quick start · Windows PowerShell

Install Python 3.13 x64, Node 22 LTS and Git. Start in the extracted MERIDIAN directory. Do not copy the 1.x private SQLite database into this repository.

```powershell
cd backend
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal, starting at MERIDIAN:

```powershell
cd frontend
npm ci
npm run dev
```

Visit http://localhost:5173. API docs: http://127.0.0.1:8000/api/docs. No `.env` file, API keys or subscriptions are needed in demo mode. For a single local server, build the frontend with `npm run build` and visit port 8000 instead. See [Development](DEVELOPMENT.md) for authenticated local mode, model setup and troubleshooting.

## Repository map

- `frontend/` — React, TypeScript, Vite, Tailwind, Lucide, Recharts, React Router, React Hook Form, Zod, Axios, TanStack Query and Framer Motion. Inter and Manrope served locally.
- `backend/` — FastAPI app, REST router, Pydantic inputs, screening service and SQLAlchemy persistence.
- `modules/` — shared Meridian 1.x parser, rank, TF-IDF, MiniLM and spreadsheet export implementation. `jobs.json`, `skills.json` and `sample_data/` supply templates and synthetic documents.
- `tests/`, `frontend/src/ui.test.tsx` — Python, API, Playwright and component tests. `docs/images/` — screenshots from the running application.
- `Dockerfile`, `render.yaml` — one same-origin demo service. `app.py` and `.streamlit/` are retained for legacy regression testing only; do not expose the legacy service or use it to bypass private-mode authorization. Old screenshots and reports refer to that build only.

## Operating limits

Public demo accepts only the exact bundled files; uploads are still transmitted to the server for validation. Never send private data there. Demo storage is disposable. Custom uploads require account authentication, a trusted installation and explicit server opt-in. English extraction is heuristic, no OCR, no calibrated hiring prediction, no multi-user enterprise identity service. Verify evidence by hand. See [Privacy](PRIVACY.md).

[Architecture](ARCHITECTURE.md) · [API](API_DOCUMENTATION.md) · [Development](DEVELOPMENT.md) · [Tests](TESTING.md) · [Deployment](DEPLOY.md) · [Release](REPORT.md)

AGPL-3.0-only. Publish the corresponding source and a visible source link for network users. Review dependency and optional model licenses before redistribution.
