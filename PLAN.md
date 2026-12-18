# Review and implementation order
1. Keep the eight views, 62 templates and JSON snapshots. Fix date/phone collisions, section bleed, duplicate skill aliases, ambiguous single letters and document validation.
2. Add optional checksum-verified ONNX MiniLM, cached CPU sessions and batch-level fallback. Separate similarity from distinct keyword and skill evidence; expose contributions.
3. Scope metrics to a single job, guard public samples, improve deletion, exports and SQLite isolation. No shared hosted database without tenant authorization.
4. Exercise existing regression suite, add real model, privacy, extraction, database and UI tests; capture fresh screenshots and refresh deployment handoff.
