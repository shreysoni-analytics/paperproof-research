# Final release verification

## v0.2.0 publication checks

On December 9, 2026, the user reported successful manual acceptance of automatic monitoring, the Chrome side panel, PaperProof Review, audited export, and inbox persistence. The release uses the same application and Chrome extension code as the accepted development commit. The changes for publication are documentation, citation metadata, and the integrity manifest.

| Check | Result |
|---|---|
| Automated regressions and build | 32 backend, 9 frozen-protocol, and 5 frontend tests passed. The production build and `pip check` passed. Pytest emitted two existing dependency deprecation notices. |
| Browser and extension | Manual capture, approved-site monitoring, inbox persistence, authenticated export, offline handling, existing-PDF audits, and mapped PDF evidence passed automated browser checks. The extension suite used temporary fixture grants. |
| Labelled audit | 3 of 3 known defects detected across 10 passages, 0 false defect alerts, 2 abstentions, and 8 of 10 passages resolved. |
| Print-risk check | One true alert and one false alarm across two controlled CSS cases. The synthetic scan took 5.3 ms for 9 nodes and 2.4 ms for a scan capped at 500 nodes. These are individual observations. |
| IRS FAQ replay | Original PDF hashes matched. The expanded original had 0 substantive section flags and the collapsed original had 2. The regenerated PDF still had 32 unresolved items. |
| Pairing and input safeguards | Tests passed for rejecting incorrect origins and credentials, limiting approved requests, ZIP bounds, and rejecting private capture destinations. The extension's only outbound request path is the authenticated, numeric-loopback bridge for approved exports and status. |
| Dependency advisories | npm reported zero known advisories for the checked lockfile. `pip-audit` reported zero known advisories for the 19 pinned runtime packages. |
| Release privacy and scope | New release text, five v0.2 screenshots, and sampled frames and metadata from the walkthrough were reviewed. The detected record-like value was a synthetic booking reference in a test. The release excludes private snapshots, job files, pairing keys, and IRS PDFs. |
| Preservation and licensing | All 82 frozen source and research paths matched v0.1.0 byte-for-byte. The engine, evaluator, and 12 archived PDFs verified. The existing software license, research terms, attribution and third-party notices matched their v0.1.0 bytes. |

See the [v0.2 validation and known limitations](application/V02_VALIDATION.md), [browser evidence](presentation/v02/README.md), and [release integrity manifest](RELEASE_INTEGRITY.json).

## Publication checks

On December 9, 2026, all 31 backend, 5 frontend and 9 frozen-protocol tests passed. The Chrome extension suite and both browser workflows passed, including desktop and mobile PDF auditing and downloads, with no unexpected page errors. The isolated candidate built successfully using the documented Windows startup script and passed `pip check`. The IRS summary was checked against the retained reports and original PDF checksums. [Application regression](application/FINAL_RELIABILITY.md)

The release screening reviewed all 24 PNG images and all 13 PDF pages. It checked file paths, text and source, image metadata, PDF objects, links and attachments. No private job files, credentials, real itinerary records or user-profile paths were identified. The apparent matches were deliberately synthetic fixture values and defensive test cases. The evidence files contain synthetic examples and aggregate research results. Third-party capture bundles, the IRS originals and regenerated PDF, and raw adjudication materials are outside the candidate.

The final publication authorization covers AGPL-3.0-only software and CC BY 4.0 research materials. The release integrity manifest includes the licensing, attribution and citation files. [Distribution terms](THIRD_PARTY_NOTICES.md) · [Release checklist](RELEASE_CHECKLIST.md)

## Practical reliability update

Verified on December 9, 2026 with CPython 3.14.6, Node 24.18.0, npm 11.16.0, Playwright 1.57.0, PyMuPDF 1.26.7 and sandboxed Chrome 158.0.8127.108. The Windows startup script installed the pinned dependencies in a fresh copy, built the frontend and returned HTTP 200 from the health endpoint. The clean environment passed `pip check`.

- Backend regression suite **31 passed**, with the two previously observed test-client deprecation warnings. This includes changed numeric values, an incomplete paragraph, a missing table row, repeated headings, interactive-label handling, explicit policy overrides, refresh of a saved audit, preservation of the uploaded PDF and a separate re-audit.
- Frontend suite **5 passed**. The TypeScript and Vite production build passed.
- Both browser suites passed on a clean candidate copy. The audit suite exercised desktop and 390-pixel mobile section review, original and regenerated downloads, explicit policy, fresh verification and mismatch handling. The five baseline scenario groups covered the synthetic demos, evidence viewer, Research Lab, capture warnings and upload or job errors. Both suites recorded zero unexpected page errors.
- Chrome extension checks passed with a mocked HTTPS fixture and the shipping sanitizer, approval and download flow. Active webpage attributes and sensitive fields were excluded. Safe search, navigation and disclosure semantics and meaningful text remained available.
- Frozen protocol suite **9 passed**. The engine and historical evidence matched the existing research hashes. The earlier Phase 1 working-copy discrepancy is documented below.
- Re-audits of two privately retained manual IRS PDFs reproduced all 88 source units and their unit-level findings. The collapsed PDF produced two substantive section findings. The expanded PDF produced none. The independently re-audited regenerated PDF contained both answer passages and retained 32 unresolved items. Both originals remained byte-identical. [Practical reliability report](application/FINAL_RELIABILITY.md)

## Earlier release audit

Audit date December 8, 2026. Windows 11 x64 build 26300, CPython 3.14.6, Node 24.18.0 and npm 11.16.0. The release app ran with FastAPI 0.165.2, Starlette 1.6.0, Uvicorn 0.38.0, React 19.2.3, Vite 7.3.8, esbuild 0.28.1, Playwright 1.57.0, PyMuPDF 1.26.7 and sandboxed Chrome 158.0.8127.108. Historical checks used the frozen Chromium 143.0.7499.4 where applicable.

## Executed checks

| Check | Result |
|---|---|
| Clean installation | Windows startup ran from a source-only copy with a new virtual environment and empty npm project install. Locked packages installed, TypeScript and Vite build passed, health endpoint returned HTTP 200, and `pip check` passed. |
| Release backend regressions | 17 passed. The test client reported two dependency deprecation warnings. |
| Release frontend regressions | 4 passed. |
| Release frozen protocol regressions | 9 passed. |
| Historical Phase 1 | 10 passed against the verified audit copy and 10 passed against the local working copy. Both recomputed coverage from all 48 archived exports. |
| Historical Phase 2 and 2B | 9 passed in each suite, with the historical browser. |
| Real-browser end to end | Five scenario groups passed. Verified all demos, source/PDF views, exact PDF and report downloads, evidence highlights, zoom, synchronized two-page navigation, inventory filters, guided policy, recoverable report-loading failure, invalid upload, ZIP replay, uncertainty, private URL rejection, and 390-pixel responsive layout. Captured five screenshots. No unexpected console or page errors. |
| Live public HTTPS | A capture of `https://example.org/` completed on the final clean stack, had one inventoried unit, and produced two one-page PDFs of 12,482 bytes. Downloaded JSON matched the API report. |
| Dependency advisory checks | `npm audit` reported zero known advisories after the Vite and esbuild updates. `pip-audit` reported no known advisories across the 19 pinned runtime packages after updating FastAPI and Starlette. Package audits reflect the databases and date checked. |
| Frozen synthetic runner smoke | Prepared the 12 included known fixtures, produced all 48 planned exports, then generated and verified a separate prediction seal. Did not score or merge the smoke results with the exploratory evaluation. |

The documented test commands are in [reproduction instructions](docs/REPRODUCTION.md). The final clean application used port 8044 and dedicated pytest temporary paths to avoid a Windows temp-directory ownership issue. Browser and dependency tests ran from the isolated copy, with Chrome's sandbox enabled.

## Application changes

| Area | Finding and action |
|---|---|
| Browser runtime | The historical Chromium predates published security updates. Live jobs now use installed Chrome with its sandbox enabled, check a minimum browser version, record the browser version, and retain offline replay and script restrictions. The frozen runner and experimental outputs stayed byte-identical. [Chrome release history](https://chromereleases.googleblog.com/2025/12/stable-channel-update-for-desktop_10.html) |
| Public capture | Kept numeric-IP pinning and rechecked redirect resolution. Explicitly denied mapped and transition addresses, and skipped malformed subresource references while counting omissions. Defensive tests simulated a DNS answer turning private on a same-host redirect. |
| Input and HTTP bounds | Added JSON length checks, rejected malformed loopback authority headers, moved supported upload parsing and storage off the async event loop, and made oversized or highly compressed ZIP assets explicit errors. Tests covered traversal, aggregate size, individual size and compression ratio. |
| Interface and artifacts | Added report retry, served a favicon that removed the browser's 404, and returned a documented 404 for an unavailable archived PDF. |
| Research display | Compared all four arms and denominators against the archived CSV and analysis. The sanitized public projection carries the same displayed verification and layout counters. The browser confirmed 99.5% is positive-decision precision, and the README supplies recall including abstentions. |
| Dependencies | Advanced the application-only FastAPI, Starlette, Vite and esbuild versions after advisories and pinned the newly required OpenTelemetry API. The starter checks installed versions against the runtime lock. [Vite advisory](https://github.com/vitejs/vite/security/advisories/GHSA-p4f5-76q4-ffq7) · [Starlette release notes](https://www.starlette.io/release-notes/) |

## Integrity and publication screening

The original workspace check verified the frozen engine, all 3 Phase 3A release ZIPs, 294 sealed-run files, the 94 source assets, 21 Phase 3D source anchors and 37 Phase 3D outputs. The historical checkpoint matched 800 of 801 paths. The lone difference is the previously reported Phase 1 working-copy script. Its exact edits and measured impact are documented separately. [Phase 1 investigation](docs/PHASE1_DISCREPANCY.md)

The proposed public tree was assembled by allowlist. Path and content screening covered machine-specific paths, credentials and tokens, external identities, unexpected archives and runtimes, and private custody material. The only email-shaped values identified during the code and fixture scan were example-domain strings in a synthetic fixture and in a defensive test. Licensed attribution text is retained. The representative PDFs opened without encryption or embedded attachments. Their hashes match the historical seal. Published charts and PDF comparison figures were checked visually. The public tree supplies the application, 12 synthetic captures, 12 representative sealed PDFs and the aggregate results. The six composite third-party captures, their PDFs and imagery remain excluded. [Source provenance](docs/REPRODUCTION.md#public-webpage-snapshot-provenance) · [Release integrity manifest](RELEASE_INTEGRITY.json)

The December 8 audit passed technical verification and deferred publication while license approval was pending. The final authorized distribution terms are recorded in the current release documentation. [Release checklist](RELEASE_CHECKLIST.md)
