# ₹0 hosting handoff · Meridian 3.0

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

## Chosen architecture

One **Render Free Web Service**, built from the repository Dockerfile. The Node stage runs `npm ci` and `npm run build`; the Python stage serves the compiled React SPA and `/api` from the same HTTPS origin. Only one free service, no separate Pages project, external database, paid plugin, LLM API, domain, pre-deploy job or persistent disk. API URLs are relative. Deep links (e.g. `/app/skills`) resolve to index.html. `render.yaml` describes the free service; the manual procedure below allows checking cost before creation.

Provider pages checked 18 December 2026 (not a guarantee of future eligibility):

- [Render Free](https://render.com/docs/free): 750 free instance hours per workspace per month, shared across free web services. After 15 minutes idle the service spins down; startup can take about a minute. Filesystem is ephemeral. No free persistent disk. No lasting session guarantee. Public demo only.
- [Pricing](https://render.com/pricing): Hobby's included outbound bandwidth is 5 GB per month and the standard build allowance is 500 minutes per month at review. Free service: 512 MB RAM and fractional CPU. Do not select a paid compute size or an upgraded build pipeline. Without payment details, over-quota use can suspend services or stop builds. **Use a new no-billing workspace. If asked for a card, payment or upgrade, stop and use local mode.** Do not use an existing workspace with metered billing enabled. Disable automatic redeploys to conserve build minutes.
- [Deploy time limits](https://render.com/docs/deploys): command build 120 min, start 15 min. The frontend uses a 120-second API timeout; this is not a provider SLA. Avoid simultaneous large jobs. Check history before resubmitting after timeouts. One worker, single-thread math libraries, three small sample documents, no runtime model download. One local smoke run was ~188 MiB RSS after browser activity, not a cloud load test. MiniLM is private and opt-in.
- [Hugging Face overview](https://huggingface.co/docs/hub/spaces-overview) says creating compute-backed Docker or Gradio Spaces requires a paid plan even though CPU Basic has no hourly charge. Not selected. No Supabase account or connection quota is needed. A shared persistent database is unsuitable for this unauthenticated synthetic demo. PostgreSQL is an optional private configuration only.

## 1. Publish clean sources

1. Sign into https://github.com/new and create an empty public repository `meridian` without generated files. Keep the AGPL license. Install Git and choose Git Credential Manager sign-in in your browser. Do not post credentials in chat.
2. Extract the source ZIP, open PowerShell at the root containing Dockerfile. Replace YOUR_USERNAME before running `remote add`.

```powershell
git init -b main
git add .
git diff --cached --name-only
git status --short
# Inspect staged files before continuing. Only the three bundled synthetic resumes belong here.
git commit -m "Publish Meridian 2.0 recruitment intelligence demo"
git remote add origin https://github.com/YOUR_USERNAME/meridian.git
git push -u origin main
```

If working from an existing Git checkout, keep its history and remote instead of rerunning initialization. Never commit secrets, `.env`, operator keys, databases, exports, node_modules, model weights or user documents. Include package-lock.json and all shared modules. Provide users the public source repository link with the demo under the AGPL.

## 2. Deploy both frontend and backend

1. Open https://dashboard.render.com and sign in with GitHub. Choose Hobby / free workspace. Authorize access to only the demo repository, or choose the public Git repository URL option where available.
2. New → Web Service → choose `meridian`, branch `main`, repository root (leave Root Directory blank), runtime **Docker**, Dockerfile path `./Dockerfile`, context `.`. Name it using an available free subdomain. Select **Free — $0/month**. Do not add a disk, database or payment method.
3. Health check `/api/health`, auto-deploy off. No custom build/start commands. Do not set `MERIDIAN_PRIVATE_KEY`, `MERIDIAN_LOCAL`, `MERIDIAN_MODEL_DIR`, `DATABASE_URL` or other secrets. Render supplies PORT. Do not add a wildcard CORS origin. Deploy only if the cost summary remains zero.
4. Inspect build logs for successful npm and pip installation, then the Uvicorn startup message. If out of resources, keep TF-IDF only and check the worker count. Never switch to paid compute. A clean Docker build has not been run in the development sandbox; inspect the actual build before accepting release.

## 3. Public acceptance gate

Open the provider-generated HTTPS URL in a private window. Confirm `/api/health` reports `private: false`, `/api/docs` opens, the landing preview loads, Explore demo produces three candidates, a second browser starts empty and both exports open. Verify comparison, role analytics, skills, history, deletion, settings and mobile menu. Reload a deep link. Check logs without sharing credentials. For optional scripted checks see TESTING.md; both scripts write screenshots or synthetic records, never real data. Record URLs only after verification. No public GitHub or Render URL has been provisioned by this release.

## Account-enabled revision

Read [AUTHENTICATION.md](AUTHENTICATION.md) before hosting. `RENDER` enables production cookies and the Render external URL is used as the default trusted origin. For other Docker deployments explicitly set `MERIDIAN_ENV=production` and `MERIDIAN_ORIGIN=https://your-host` behind HTTPS. On a custom domain override MERIDIAN_ORIGIN accordingly. No password signing secret is required. Never set MERIDIAN_DEV_OUTBOX on a shared service. Do not enable MERIDIAN_ALLOW_UPLOADS for the public demo. If SMTP is unavailable recovery will report unconfigured (503); free hosts may block SMTP. Only use an authorized free mail service. Never accept billing to activate it.

The free container filesystem can lose **accounts, sessions and workspaces** on replacement. For durable use provide a separately controlled secure database and test migrations first. Public testing: register with a synthetic account, check `/app/dashboard`, log out, verify redirect on `/app/history`, then confirm the separate `/demo/dashboard` has no account records. Check Secure/HttpOnly/SameSite flags on the HTTPS host, test delivery with a mailbox you control if configured and verify no request-body logging. No hosted deployment was performed.

## 3.0 release gate

Rechecked provider pages 18 December 2026. Render Free PostgreSQL expires after 30 days: unsuitable for durable accounts. Docker Spaces still require paid creation. No provider was provisioned. No-card eligibility for your specific account is unverified. Do not add billing details. For guaranteed no external account, run locally. Before considering public demonstration run `docker build -t meridian:3 .` and `docker run --rm -p 127.0.0.1:8000:8000 -e MERIDIAN_ORIGIN=http://127.0.0.1:8000 meridian:3` and verify `/api/health`, `/login`, and the synthetic workflow. These Docker commands could not be executed here (Docker unavailable). For durable deployments execute the offline migration in V3.md against a backup-tested database before switching traffic. Use single-worker HTTPS, same-origin cookies and the exact server-only origin. Do not enable private uploads on public free hosting.
