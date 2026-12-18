# Meridian 3.0 · account setup and security

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

## First run

Use the two terminals in [README.md](README.md). No signing key or paid identity service is needed. Visit `/register`, enter a synthetic name, a unique email address and a new password of 12–128 characters. Use at least six distinct characters and three character classes: lowercase, uppercase, number, symbol. Accept the terms. Successful registration creates an authenticated session and opens `/app/dashboard`. The header menu shows the account name, email and **Log out**. Login is `/login` (`/signin` redirects there). `/app/*` requires a current session. `/demo/*` is a separate synthetic workflow, not a registered login. An unauthenticated `/api/auth/me` response of 401 is normal.

## Storage and migration

Stop all backend processes, back up the database to protected storage outside this repository and use the same working directory as before. From `backend`, install `python -m pip install -r requirements.txt`, then start `python -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log`. The variables in `.env.example` are examples, not automatically loaded. Local default `sqlite:///demo.sqlite` is relative to the API working directory; despite its name this file now contains account records. Protect it. Set DATABASE_URL to an absolute SQLite URL or a protected PostgreSQL URL at process startup for a different store. Use Python 3.13 with SQLite 3.35 or later for atomic DELETE RETURNING. PostgreSQL requires the psycopg dialect and a role with initial schema creation rights. Enforce TLS for network connections.

The migration is additive and idempotent: SQLAlchemy `create_all` creates missing tables on startup using the existing engine and declarative base. No automatic import or assignment of prior anonymous records. Existing `workspace_v2.owner` is an indexed 64-character column. Account rows now use the authenticated user ID (`usr_` and a random 32-character hex suffix) directly. Demo and legacy capability owners remain 64-character hex digests and cannot equal a user ID. Owner is never accepted as a body field. Candidate, attachment, rank and evidence data are nested in the owned snapshot. Settings use their own owned record. Do not manually assign legacy snapshots to an account without an audited identity mapping. Old operator bearer access remains an optional backend compatibility mechanism only when MERIDIAN_PRIVATE_KEY is explicitly set. Leave it unset for normal multi-user and demo operation. To roll back, stop writes and restore the backup and previous software together.

New tables:

- `meridian_users`: opaque ID, normalized unique indexed email, full name, optional company, Argon2id hash, active and verified flags, creation/modification/last-login UTC epoch timestamps.
- `meridian_sessions`: SHA-256 digest primary key, indexed user foreign key and absolute expiration. No raw session secret stored in SQL.
- `meridian_resets`: SHA-256 digest primary key, unique user foreign key and absolute expiry. A new link replaces its predecessor; successful redemption atomically consumes the digest, sets the new password and invalidates all existing sessions for that user.

`create_all` does not alter conflicting tables. If using a modified schema, compare columns before switching. Do not delete user rows directly without also deleting their workspace aggregates; the shared owner column is not a database FK. No self-service account deletion is implemented.

## Session and browser configuration

Sessions are opaque 256-bit secrets from `secrets.token_urlsafe(32)`; there is no JWT, signing secret, refresh flow or shared hardcoded password. Only a digest is persisted. Cookie: HttpOnly, SameSite=Lax, Path=/, no Domain, 12-hour server lifetime without Remember me (browser-session cookie) or 30-day absolute lifetime with Remember me. Login rotates the cookie. Session validity and active status are checked in SQL, and logout deletes the session. Production uses Secure and the `__Host-meridian` name. The frontend restores before mounting protected components, checks again on focus and periodically, clears the query cache on logout and broadcasts changes to other tabs. No registered credential is written to localStorage or sessionStorage. The synthetic demo capability remains in tab storage.

Set `MERIDIAN_ENV=production` and `MERIDIAN_ORIGIN` to the exact HTTPS frontend origin without path. On Render production is automatic and `RENDER_EXTERNAL_URL` is the fallback origin. `COOKIE_SECURE=1` can force Secure outside production, never disable it in production. Use one HTTPS origin behind a trusted reverse proxy, forward only trusted client IPs, serve the app as a top-level page, and never deploy a wildcard credentialed CORS policy. For local development use localhost consistently with Vite on 5173. For a production-style build served locally by FastAPI use `MERIDIAN_ORIGIN=http://127.0.0.1:8000` in development. Set origin before server startup. A wrong URL can block sign-in or send incorrect reset links. Never derive recovery links from untrusted Host headers.

All account mutation requests require the non-simple `X-Meridian-Request: 1` header and origin checks. Authenticated mutations also require `X-CSRF-Token` bound to the opaque cookie. The browser client receives this non-session value via response headers and keeps it in memory. No refresh endpoint is necessary. Password hashes use Argon2id with 32 MiB, three iterations and one lane, independent salts, and at most two concurrent password operations per process. Incorrect, inactive and unknown accounts share the same login error. Per-IP and per-email throttling is per worker, resets on restart and does not replace production abuse monitoring. Registration rejects duplicates with 409, which can reveal account existence. Registration does not prove address ownership; verified remains false until successful email recovery. No MFA or enterprise federation.

## Password recovery

Configure **one** delivery method. No mail service is bundled. If missing, forgot-password returns 503 regardless of account rather than pretending mail was sent.

**Development outbox, no network or payment:** from backend PowerShell before starting Uvicorn:

```powershell
$env:MERIDIAN_ORIGIN='http://localhost:5173'
$env:MERIDIAN_DEV_OUTBOX=Join-Path $env:LOCALAPPDATA 'Meridian\test-mail'
```

Use a directory outside the repository with access restricted to you. Restart the API. Request a reset at `/forgot-password`, open the newest `.eml` with a mail reader, follow the link, and delete the message. If reading raw MIME, decode quoted-printable before copying. A development outbox contains active recovery secrets and must never be shared or served publicly. Never enable it on a shared server. In production the outbox is ignored.

**Email delivery:** use an authorized no-cost SMTP relay with STARTTLS. Configure server-only `SMTP_HOST`, `SMTP_PORT` (default 587), `SMTP_FROM`, and, if required, `SMTP_USER` and `SMTP_PASSWORD` in the process secret manager. Configure public HTTPS origin as above. SMTP over implicit TLS on port 465 is not implemented. Some free hosts restrict outbound SMTP; verify network egress and delivery to an inbox you control before promising email recovery. No DNS, SMTP credentials or billing were configured in this project. Do not post secrets in chat. Mail is sent in a FastAPI background task, without a durable queue or retries. A 202 acknowledges a request, not delivery. Errors are logged without email addresses or reset links.

Links use `/reset-password#token=…` to keep secrets out of HTTP URLs and are removed from the address bar after capture. Tokens are single-use for 20 minutes; reloading the page may require reopening the email. A successful reset requires another sign-in. Never log request bodies or email messages.

## Privacy boundary

Public demo uploads are always exact synthetic samples. Registered accounts are also synthetic-only by default. Only on an isolated, authorized server may you set `MERIDIAN_ALLOW_UPLOADS=1` to permit regular PDF/DOCX uploads, explicit retention and local MiniLM for signed-in users. This enables these features for **all** accounts, including new registrations. Restrict network access, secure the database and restrict enrollment externally before processing any personal data. Never set it for a public installation. Render explicitly disables it. No account or recovery persistence is guaranteed on ephemeral storage.
