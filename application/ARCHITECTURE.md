# Local application architecture

The application directory owns all app code and writable job data. Startup serves the compiled React/TypeScript interface and FastAPI API on 127.0.0.1. Vite builds the static frontend. The local service uses a single worker queue and runs each analysis in its own Python subprocess. Browser contexts are created afresh for source inspection, fixed exports and adaptive candidates.

The worker adapter verifies the complete Phase 3A engine manifest against the independently recorded SHA-256 and imports its existing inventory, verifier, policy, localized diagnosis and candidate selection modules. It launches installed Google Chrome with its browser sandbox enabled, requires version 158.0.8127.108 or newer, and records the browser version in each report. The live browser is separate from the historical research runtime. The adapter adds source admission, capture, job boundaries, source preview, evidence rendering and reporting. Archived benchmarks use the original sealed artifacts.

## Job lifecycle

1. Admission validates a bounded UTF-8 HTML file, safe ZIP, public HTTPS address, or built-in case. Source payloads are stored with per-resource SHA-256 values. ZIP files are read in memory and are never extracted with supplied filenames.
2. The worker creates a source preview and inventory, infers policy, runs default export and structural, visual and functional checks, records diagnoses, and calls the frozen candidate search and selection routine. Demo jobs additionally execute blanket recovery.
3. PyMuPDF renders the final PDFs into local page images. The job saves the PDFs, PNGs, machine report, human Markdown report and process log. The API can serve only fixed artifact names and bounded page numbers within a validated job ID.
4. React polls real events and job state. The viewer synchronizes page selection and zoom and maps available PDF point coordinates to percentages of each rendered page. Missing or unsupported geometry has no overlay. The research view reads the frozen Phase 3D metrics and analysis JSON.

## Capture and isolation

- Remote capture accepts public HTTPS on port 443. Every hostname and redirect is resolved, with private or special-use answers rejected. The TCP sockets connect to an approved numeric address with the original hostname for TLS, without forwarding a proxy, cookies or credentials. Subresources are bounded, same-host and limited to supported CSS, image and font responses.
- In-browser replay denies missing routes, later navigation, downloads, forms and frames using the frozen route policy. Chromium DNS is disabled by the adapter. Script execution is disabled for uploads and public pages. Only the fixed, hash-checked synthetic demonstrations may execute their archived inline behavior. Neither uploaded HTML nor source links are embedded as active frontend content.
- The server binds loopback, enforces Host and Origin restrictions and applies a same-origin browser content policy. The frontend does not activate links in analyzed content. Source preview and PDF viewer use images. Users can download PDFs for use in another viewer.
- The application bounds input bytes, JSON bodies, ZIP entries, expansion and compression ratio, HTML elements, source dimensions, final PDF pages and PDF size. It allows six queued/running jobs with one subprocess active, a 110-second wall-clock limit and a monitored 100 MB per-job artifact guard. It stops taking jobs after 60 stored jobs or approximately 240 MB. These controls assume a single local user.

## User policy

User overrides are attached to stable inventory IDs and create a new job from the same stored snapshot. The adapter passes those overrides to the existing policy function. The original job and historical benchmark stay intact. The report identifies inferred classifications, user requirements, policy evidence and uncertainty. User-guided runs were not tested in the frozen pilot.

## Existing-PDF audit

The app accepts a snapshot and a user-supplied PDF as one bounded upload. The original PDF is stored for attachment download. Inside the supervised worker, the adapter checks the PDF and gathers bounded pairing evidence before invoking the frozen verifier on the uploaded bytes. A mismatch leaves an identity report and no unit verdicts. Guided re-audits keep the same original. A separately queued candidate generates from the stored source and current policy. The adapter compares the approved source manifest and original PDF fingerprints, calls the verifier again on the final candidate bytes, and reports same-source unit transitions and possible textual additions. [PDF audit behavior](PDF_AUDIT.md)

The application captures initial screen scope before the frozen inventory probes alternative states. Reports retain independently recorded screen and print visibility. A Chrome extension can hand off an approved snapshot as a local file or use the paired loopback endpoint. The browser monitor produces only structural risk metadata. The managed export stages an ordinary offline print, audits the resulting PDF using the existing verifier, and reuses the candidate path when the user requests regeneration. Reviewer decisions use job-local metadata separate from the verifier report. The Research Lab still loads the archived results. [Extension privacy](extension/PRIVACY.md)
