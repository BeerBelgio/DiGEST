# Data exchange boundary — design only

Private proposal, not an API or a compatibility claim. DataBrag 0.4.0 candidate preserves source observations; its Development Chronicle export is not integrated. The consumer accepts a source-neutral, versioned, explicitly authorized export, not a DataBrag SQLite database, import path, token or raw observation log. No direct dependency on DES or DataBrag.

Candidate envelope: schema/version, dataset ID, source reference (non-sensitive), observation/as-of time, stable metric IDs, labels, values (number or null), units, quality (observed/estimated/missing/synthetic), optional provenance receipts and coverage status. Preserve unknown vs zero; reject incompatible versions, duplicate IDs, nonfinite values and malformed inputs; do not infer deletion from missing data. Any mapping is a consumer decision, not a collector fact. Explicit allowlist for fields sent outside the source system; no publication by default.

Next: agree a minimal shared fixture with DataBrag, validate producer and consumer independently, implement adapter after agreement. Demonstrate same dataset -> two renderer contracts, preserve last-good state on invalid/repeated/stale input, replay from an explicit checkpoint. Temporal event export and organic interpretation are separate gates. No live integration implemented or tested.
