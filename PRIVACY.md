# Privacy and security boundaries

> **3.0:** [Current implementation, setup, migration, tests and limitations](V3.md). This supersedes earlier release notes.

Meridian assists a human reviewer, never hires or rejects. A score measures document alignment only. Do not rely on rank without examining missing evidence, the requested role, job relevance and possible bias. Do not add names, demographics, proxy terms or sensitive traits to skill dictionaries or requirements.

## Public demonstration

Only unchanged `Alex.pdf`, `Sam.docx`, `Taylor.pdf` with matching bytes are accepted. The sample button references server-side copies. A selected file is transmitted **before** the server can verify it; never choose a real file. Only synthetic text belongs in the editable job fields. The browser creates a 256-bit random tab capability; the server filters every workspace request by its hash. This is not identity authentication. A copied tab can share sessionStorage; use separate browser contexts to test isolation. Anyone holding that capability can access that workspace. Ending a session clears tab credentials but is not deletion. Delete screenings first. Synthetic preview and API schema are public.

Drafts expire in 15 minutes. Demo runs and settings expire in 24 hours; ephemeral storage may disappear earlier. Expired data is hidden from queries and purged on a subsequent database write, not by a scheduled erasure job. Delete directly for immediate logical removal. Failed files contribute sanitized names and diagnostic messages, not document bodies. Files may be temporarily spooled by multipart handling, then closed at request completion. No upload directory or static resume URL is published.

## Private use

See [AUTHENTICATION.md](AUTHENTICATION.md) for account isolation, recovery and data retention. Accounts store profile information, salted Argon2id password hashes and timestamps. Authentication uses an opaque HTTP-only cookie, not localStorage. Only synthetic data should be used on public installations. No managed identity or MFA is included. Workspaces are per user, not shared across a company. Use HTTPS, encrypted disks, limited access and appropriate consent. Credentials and email messages must never be logged.

Original retention is off by default. Extracted text, contact details, reviewer edits and scores are retained with private runs unless deleted or expired. Optional originals are base64, not encrypted. Export excludes raw text, original attachments and dedicated email/phone columns, neutralizes common formula prefixes and masks some inline contact strings. Names, filenames and free-text fields can still identify people. Protect downloads independently. SQLite secure_delete does not erase backups, client memory, transaction journals or storage snapshots. The server does not intentionally log resume content. Keep access logs disabled and deployment logs free of secrets.

No malware scanner, formal security audit, fairness audit, rate-limiting gateway, parser sandbox, guaranteed availability or tested disaster recovery. Limit input to trusted documents. Review applicable employment and privacy law before real use.
