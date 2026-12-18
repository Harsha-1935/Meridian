# Architecture & interview notes

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

```text
Recruiter browser ── React Router / TanStack Query ── /api/*
       │                                                │
       └── Vite assets (FastAPI in production)     FastAPI + Pydantic
                                                        │
                                    owner scope ────────┼── SQLAlchemy ─ SQLite / PostgreSQL
                                                        │
                                         parser → reviewer → engine → rank → export
```

React owns navigation and form state. Axios uses HTTP-only browser sessions with a CSRF header on registered routes, and a distinct per-tab capability on demo routes. Vite proxies requests in development. FastAPI validates the payload, runs synchronous CPU work in a worker thread and commits one versioned screening snapshot. A process lock serializes PyMuPDF parsing. At most 20 documents per job and no paid queue. Progress is upload bytes followed by named processing states; no fake percentages. This is bounded request/response processing, not a durable job scheduler. Charts use Recharts and live query data. The public preview uses a cached real run on synthetic files. The ML layer is classical feature extraction with optional embeddings, not a trained predictor of employee performance.

## Reading evidence

PyMuPDF reads the PDF text layer. python-docx reads paragraphs and table cells. The app checks extension, signature, 5 MiB per file, 20 files totaling at most 25 MiB, 30 PDF pages, 25 MB expanded DOCX entries and 100,000 extracted characters. SHA-256 catches duplicate bytes within a batch. A failed document adds a warning rather than aborting other files. Image-only pages need an external local OCR step. Multi-column order, graphics and headers may be lost.

Regular expressions identify contact strings, first-line names, degrees and labelled sections. Titles and employers work best with Job title: and Company: lines. Total, Relevant and Internship experience use explicit labels such as Relevant experience: 2.5 years. No employment date arithmetic or project-to-work conversion. Inspect every field. A blank skill list means no confirmed mentions. In skills.json spaces separate skills and underscores join words. Aliases map to canonical spellings; longer expressions are consumed first and word boundaries distinguish Java from JavaScript and C from C++. Ambiguous tokens such as Go need review. Only explicitly labelled job lines suggest mandatory skills; reviewers enter degree alternatives and year requirements manually.

## Score derivation

- Skill 40: 100 × intersection size / requested count. With two lists, 0.8 required + 0.2 preferred; one list receives full weight; neither excludes this component.
- NLP 25: scikit-learn fits TfidfVectorizer separately to each pair. Raw term counts are multiplied by 1 + ln((1 + 2)/(1 + document frequency)), then L2 normalized. Cosine is the normalized dot product × 100. Pairwise fitting prevents a third upload from changing previous scores. Only the controlled task vocabulary in engine.py contributes. Missing vocabulary on either side excludes NLP. Repetition can still distort results.
- Experience 15: min(100, 100 × relevant years / requested years), only with explicit evidence and positive minimum.
- EducationFit 10: normalized degree (including selected BSc, MSc, MBA and technology expansions) in comma-separated alternatives yields 100, known nonmatch 0. No equivalency inference. Unknown degree or unspecified requirement excludes the component.
- Keywords 10: distinct supported job task tokens found / distinct job task tokens, excluding canonical skill words. Overlaps with NLP by design. Missing usable text excludes this component.

NumPy averages active values with their configured weights. Example: only skills 75 and NLP 60 available → (75×40 + 60×25)/65 = 69.23. No positive active weights produces no score. Stable descending sort with shared competition ranks; unscored rows last. Default bands 45 and 75. These thresholds have no predictive calibration. Rankings show evidence gaps, not capability gaps.

## Privacy and persistence

No image, demographic field, contact or candidate name is supplied as a scoring feature. A controlled vocabulary and line filters reduce incidental matches; they cannot guarantee absence of proxy bias or handle every layout. Use reviewer corrections and audit differences. Do not deploy as an autonomous employment system.

`workspace_v2` is an isolated SQLAlchemy table: `id` (32-character primary key), `owner` (indexed SHA-256 capability digest), `kind` (settings/draft/run), `expiry` (indexed Unix timestamp, zero for manual deletion), `created` (Unix timestamp) and JSON `payload`. The aggregate includes job description, selected skill lists, settings snapshot, errors, candidates with separate random IDs, extracted skills, component scores, evidence and ranks. Overview is a small materialized JSON projection queried by history, avoiding returning original files and text for all sessions. History is fetched in pages of 100; one role has at most 20 candidates. A draft is atomically changed to a run once. Deleting a candidate re-ranks survivors and updates the projection in one transaction; the last removal deletes the entire aggregate. No orphan child records. Concurrent edits to the same aggregate are not supported.

On first startup SQLAlchemy creates missing tables. Migration is additive: the original `screenings` table has no owner column, so it is deliberately not imported. There is no automatic migration of pre-release schemas. Back up private storage before upgrading. The local SQLite file path is relative to the backend working directory. PostgreSQL uses the same JSON layout. Database credentials are never served to the browser. See PRIVACY.md for credential and retention boundaries.

Pandas prepares export rows and OpenPyXL writes workbooks. CSV and Excel omit dedicated contact, raw text and original-file columns; free text is not guaranteed anonymous.

## Release changes and evidence boundaries

- 128 skills in 16 categories and 22 default aliases. The parser checks case and surrounding context for short programming tokens. It recognizes alternative headings, captures separate job, internship and project ranges and reads explicit month durations as fractions of a year. Education range endpoints are potential completion years, not degree verification. Review ambiguous dates, names, organizations and combined roles manually. No inference from career gaps.
- Required/preferred lines are omitted from task similarity. The keyword component excludes skill tokens and generic verbs; it measures distinct coverage rather than frequency. Some task vocabulary intentionally overlaps TF-IDF; those are correlated signals, not independent validation. Set Keywords to 0 and redistribute its weight in Settings to remove that overlap. Skill evidence explicitly marked unreadable excludes the component and associated gaps. No usable words means no textual score.
- The optional encoder is [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) (Apache 2.0 model, quantized AVX2 ONNX artifact). modules/semantic.py verifies SHA-256 of model and tokenizer before loading, uses single-threaded CPU execution, disables fixed padding, truncates to 256 tokens and mean-pools token embeddings. Embeddings are L2-normalized. Semantic score = 100 × cosine clipped to [0,1]. Only filtered task terms in original order are encoded, not full resumes, contact details or raw descriptions. This loses context and negation. Inputs in reports are previews of at most 1,200 characters. In-process LRU holds the model, never candidate vectors. Results can vary slightly between CPU/runtime versions.
- NLP = (1 − share/100) × TF-IDF + (share/100) × semantic. The configured NLP budget is split rather than adding another score. Fallback keeps the entire NLP weight for TF-IDF if usable. The audit uses each available weight divided by their sum to calculate point contributions. A high score with many exclusions requires particular scrutiny. Semantic closeness is not competence.
- Dashboard process counts reflect the original saved batch, including skips; profile-based analytics use retained profiles only. Legacy sessions without Parsed use retained count. Failed-only attempts do not create sessions. Storage employs secure_delete, a five-second busy timeout, hidden SQL parameters, time-based cleanup on read and per-connection in-memory demo databases. SQLite secure_delete does not sanitize backups or client downloads. Concurrent independent inserts are tested; simultaneous edits of the same snapshot are not supported.
- Demo mode checks filenames and exact bytes before parsing. Streamlit receives uploads before this check, so never submit private files to a public server. Candidate text is read-only in the demo. Job inputs are still editable; the software cannot certify that typed text is synthetic. DOCX archives with excess entries, excessive expanded size or a VBA project are rejected. Spreadsheet output strips illegal controls, neutralizes formula prefixes and masks common embedded emails and phones. Not a full de-identification system.

## Authentication extension

`frontend/src/Auth.tsx` restores the current account before mounting the protected router. `backend/auth.py` adds users, server sessions and one-use password reset digests to the shared SQLAlchemy base. `backend/db.py` resolves each authenticated request to its server-owned user ID. The existing workspace owner field stores this ID directly, with a disjoint namespace for demo digests. Role details, error reports, attachment downloads, nested candidate edits and all exports resolve their owning record first. Account and demo query caches are separate; logout clears cached results. See [schema and migration notes](AUTHENTICATION.md).

## Meridian 3.0 — data flow

```mermaid
flowchart TD
  SPA[React Router + TanStack Query] -->|cookie + CSRF| Auth[FastAPI account dependency]
  SPA -->|synthetic capability| Demo[Demo owner]
  Auth --> Work[Jobs, reviews, questions and reports]
  Work --> DB[(Owner-scoped SQLAlchemy records)]
  Auth --> Run[Screening API]
  Demo --> Run
  Run --> Parser[PDF and DOCX extraction]
  Parser --> Review[Human review]
  Review --> NLP[Skill rules + TF-IDF + optional MiniLM]
  NLP --> DB
  DB --> Snap[Application snapshots and workflow history]
  Snap --> Insights[Filtered workspace insights]
  Snap --> Report[PDF, CSV and XLSX]
```

See V3.md for the versioned JSON schema and migration. Only the registered account dependency exposes the new workspace router.
