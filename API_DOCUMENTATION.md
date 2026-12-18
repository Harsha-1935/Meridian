# Meridian REST API · v2

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

Same origin, prefix `/api`. See `/api/docs` and `/api/openapi.json` for routes and schemas. Authenticated workspaces use a server-issued session cookie. No user ID or Authorization header is sent by registered users. Demo-only requests use `Authorization: Demo <random 64 hex characters>`; this selects a different owner even if a registered cookie is present. Responses use JSON except downloads and 204. Errors use `detail` (401 unauthorized, 404 missing or expired, 409 stale transition, 413 size, 422 validation). API responses use no-store. Submit requests with Content-Length.

| Method and path under /api | Behavior |
|---|---|
| GET /health, /preview | Public status/private flag and synthetic role preview, respectively |
| GET /catalog | Templates, exact sample sizes, private flag and settings |
| GET /settings, PUT /settings | Retrieve or replace one workspace configuration; send the GET object with edits. Weights total 100; threshold bands strictly increasing. Unknown keys rejected. |
| POST /requirements | JSON `{"Description":"Required: SQL\nPreferred: Excel"}` → Required, Preferred, Mentions |
| POST /screenings | Multipart fields `job` (JSON string), `files` (repeated) **or** `samples=true`; 201 `{id,Rows,Errors}` draft for manual review, not yet a final screening |
| POST /screenings/{id}/analyze | JSON `{}` or `{"corrections":{"candidateId":{"Skills":"Python, SQL","SkillsUnknown":false}}}`. Private mode additionally accepts extracted field corrections. Returns ranked snapshot; not repeatable on same draft. |
| GET /screenings, /dashboard/summary | `offset=0&limit=100` (maximum 200), newest first `{total,items}` overview records |
| GET /screenings/{id}, /screenings/{id}/rankings | Summary, requirements, method, weights, errors, Rows without raw text or contact fields |
| GET /screenings/{id}/skill-gaps, /dashboard/analytics?id={id} | Skill frequencies, coverage, distribution and processing counts |
| DELETE /screenings/{id} | 204 remove owned run or draft |
| GET /candidates?screening={id} | Ranked candidate list (20 maximum per screening) |
| GET /candidates/compare?screening={id}&ids={a},{b} | Subset of candidate rows by IDs |
| GET /candidates/{id}.{candidateId} | Individual profile, evidence text, job, component audit |
| DELETE /candidates/{id}.{candidateId} | 204 remove and rerank; last removal deletes run |
| GET /candidates/{id}.{candidateId}/original | Owner-only binary if private and explicitly retained |
| GET /exports/{id}/csv or /exports/{id}/excel | Protected attachment; optional `?candidate={candidateId}` for one profile |

Job JSON: `{"Title":"Analytics Engineer","Company":"","Description":"Build reporting dashboards","Required":["Python","SQL"],"Preferred":["Tableau"],"Years":2,"Degree":"BSc, BTech","Extra":""}`. Only Title and Description are required. Candidate ID is the `id` inside each row, distinct from the outer screening ID. Null means unavailable; scores are percentages. One damaged document does not cancel valid documents. Structural violations and unauthorized demo uploads reject the batch.

## Synthetic request example (Python)

```python
import httpx, secrets, json
with httpx.Client(base_url='http://127.0.0.1:8000/api/', timeout=120,
                  headers={'Authorization':'Demo '+secrets.token_hex(32)}) as c:
    job={'Title':'Analyst','Description':'Build dashboards','Required':['SQL']}
    draft=c.post('screenings',data={'job':json.dumps(job),'samples':'true'}).raise_for_status().json()
    result=c.post(f"screenings/{draft['id']}/analyze",json={}).raise_for_status().json()
    print([(r['Rank'],r['Score']) for r in result['Rows']])
    c.delete(f"screenings/{draft['id']}").raise_for_status()
```

## Account API

Use JSON. Send `X-Meridian-Request: 1` on all auth POSTs. For authenticated POST, PUT or DELETE requests (including logout) echo the `X-CSRF-Token` response header from login, registration or `/me` and send the session cookie. Do not use a Demo header with account actions. The same-origin React client handles this automatically. Password confirmation is checked by the form. Public user responses contain only `id, full_name, email, company_name, is_verified`.

| Route | Body and result |
|---|---|
| POST `/api/auth/register` | `full_name`, `email`, `password`, `company_name` optional, `accept_terms: true`; 201 public user, session cookie and CSRF header. Duplicate email 409. |
| POST `/api/auth/login` | `email`, `password`, optional `remember` boolean. 200 user, cookie and CSRF header; 401 invalid or inactive. |
| GET `/api/auth/me` | Cookie required. 200 user plus CSRF header or 401. A demo header alone never signs in. |
| POST `/api/auth/logout` | Empty JSON object. 204, session revoked, cookie cleared. |
| POST `/api/auth/forgot-password` | `email`. Generic 202 for matching or nonmatching accounts when mail is configured, 503 otherwise. |
| POST `/api/auth/reset-password` | `token`, `password` (new). 200 message, prior sessions revoked. Invalid, expired or consumed link: 400. |

Validation failures use 422, failed CSRF/origin checks 403, throttling 429 with Retry-After. No reset or session secret appears in JSON. No refresh route: sessions have an absolute expiration. See AUTHENTICATION.md for delivery and cookie settings.

## 3.0 registered endpoints

Cookie required. Same CSRF/Origin policy as above; interactive schemas at `/api/docs`. Errors: 401 missing/expired session, 403 invalid CSRF, 404 missing or inaccessible record, 409 conflict, 422 invalid fields. Never submit owner IDs.

- GET /api/auth/account → preferences and recent events. PUT same: email, full_name, password (current), optional new_password, company_name, workspace, formats (Both, PDF, DOCX). Session rotates; use returned CSRF header.
- GET /api/work → jobs, people. POST /api/work/jobs → Opening (existing Job plus Department, Status, Weights). PUT /api/work/jobs/{id} replaces editable fields; DELETE removes the opening, not its historical snapshots. Duplicate by POSTing a copy without server metadata. Status Draft, Active, Paused, Closed, Archived.
- POST /api/work/description multipart file → text (trusted installations). POST /api/screenings now accepts optional multipart opening ID. Title must match active opening; per-run criteria are reviewable, weights taken from saved job. Without ID a registered screening creates a role.
- PUT /api/work/status/{session.candidate} with stage, note, revision (event count) → saved event. 500 events per application, 2000 characters per note. GET /api/work/questions/{session.candidate}?difficulty=Applied&variant=1 returns five template prompts. Difficulty Foundation, Applied or Advanced.
- GET /api/work/report/{kind}/{fmt}?job=...&ids=... for Candidate, Comparison, Job, Gaps, Pipeline or Interview; pdf, csv or xlsx. ids are comma-separated session.candidate pairs. Candidate/Interview require one, Comparison 2–6, Job requires job ID. All requested IDs must belong to caller and match scope. Interview accepts question query parameters.
