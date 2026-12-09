# PaperProof local API

Base URL: http://127.0.0.1:8040. Machine-readable OpenAPI is available at /openapi.json. POST responses return a job object with HTTP 202 unless validation fails. The service expects same-origin browser requests and is intended for one local user.

| Endpoint | Contract |
|---|---|
| GET /api/health | Local service readiness |
| GET /api/jobs | Processing history, newest first |
| GET /api/demos | The available runnable cases and their archive IDs |
| POST /api/jobs/demo/{name} | Start disclosure, tradeoff or overlay from the hash-checked source |
| POST /api/jobs/url | JSON object with a public HTTPS url string |
| POST /api/jobs/file?name=... | Send raw UTF-8 HTML or ZIP bytes. No multipart envelope. |
| POST /api/jobs/audit?name=...&pdf_name=... | Send source then PDF as one binary body. `X-PaperProof-Source-Bytes` identifies the source length. The limits are 12 MB for the source and 18 MB for the PDF. |
| GET /api/jobs/{id} | Job state, actual stage events, timestamps and any failure |
| POST /api/jobs/{id}/policy | JSON object whose overrides property maps inventory IDs to required/excluded. Applies explicit updates in a child job. An empty object refreshes a prior audit using its saved settings. |
| POST /api/jobs/{id}/candidate | Bodyless request on a matched, completed audit. Generates a separate PDF and re-audits the final bytes against the same approved snapshot. |
| GET /api/jobs/{id}/report | Source metadata, per-output measurements, inventory, policy, findings, diagnoses and recovery decisions |
| GET /api/jobs/{id}/artifact/{asset} | Allowed downloads are default.pdf, adaptive.pdf, blanket.pdf when generated, report.json, report.md and source.png |
| GET /api/jobs/{id}/pages/{arm}/{page} | Raster evidence for a one-based PDF page in default, adaptive or blanket |
| GET /api/research | Frozen Phase 3D metrics, accuracy, limits and thresholds |
| GET /api/research/archive/{demo}/{arm} | Original archived PDF from one demonstration case |
| GET /api/research/document/{name} | Allowlisted metrics.csv, report.md, acceptance.md, verification.md or tradeoff.png |

Status values are queued, running, completed and failed. A completed report can still contain missing/impaired, uncertain or unsupported findings. PDF point rectangles come only from the engine. No rectangle means the viewer has no supported location to highlight. The unit report retains structural, visual and functional state, evidence text and the original engine status.

New reports include an optional `source.capture_quality` object with `status`, `headline`, and `signals`. The job response exposes the same object as `capture_quality` once a preview exists. Earlier saved reports can omit it. Capture review and execution state are independent. A `review` warning can occur alongside a completed execution. [Capture-quality rules](CAPTURE_QUALITY.md)

Audit reports identify the uploaded PDF as `outputs.default` and expose its original bytes through `artifact/default.pdf`. The `audit` object contains the pairing assessment, verification status and original SHA-256. An apparent mismatch leaves the paired report and original PDF available, with no content comparisons. A guided audit copies the same original. Candidate jobs are separate outputs and record the starting audit ID as `candidate_for`. [Existing PDF workflow](PDF_AUDIT.md)

The optional `section_review` groups issues, unresolved units and possible missing table rows. It carries the original unit counts and lists browser interface and explicit omission findings by unit ID. Each unit retains the engine's `policy` and all verifier fields. The additional `audit_policy` is the review requirement shown by the application. Candidate jobs expose `candidate_audit` with parent ID, source and PDF SHA-256 values, pairing, fresh verification status, per-section changes, link-annotation totals and possible text additions. Their downloadable regenerated output is `artifact/adaptive.pdf`. A candidate with inconclusive pairing has no comparative verdict.

New analyzed units can carry a `scope` object with the initial screen CSS state, print CSS state, relevance group, and reason. This is separate from the verifier. A saved Chrome snapshot can provide bounded self-reported pre-review counts as `source.capture_scope`. Uploading these counts grants no trust and does not influence the pairing gate or verifier.

Common errors are 403 for cross-site access, 404 for unknown or unavailable resources, 409 for guiding an unfinished job, 411 for JSON without a declared content length, 413 for oversized requests, 422 for invalid inputs or override IDs, 429 for a full queue, and 507 when local history reaches its cap. URL and policy requests accept up to 48 KB of JSON. Completed reports identify the Chrome version used.

The opt-in v0.2 bridge accepts `POST /api/extension/export` with explicitly approved `text/html` and a declared length of at most 2 MB. `POST /api/extension/status/{id}` accepts an empty request and returns bounded status for jobs created by the bridge. Both endpoints require the configured extension origin and session bearer key. `GET /api/jobs/{id}/review-status` reads separate same-origin reviewer decisions. The matching POST accepts a flagged section ID and `reviewed`, `dismissed`, `confirmed`, or null to clear the decision. These decisions leave the verifier's report and PDF files intact.
