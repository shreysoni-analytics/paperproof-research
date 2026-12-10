# PaperProof v0.2 validation

These checks are local development tests. The published `v0.1.0` tree, frozen engine, sealed predictions and exploratory evaluation are preserved independently.

## User-reported manual acceptance

For v0.2.0, the user reported successful manual checks of automatic monitoring, Chrome's side panel, the review interface, audited export, and the persistent review inbox. The automated results below were recorded separately.

## Labelled PDF audit checks

The application was tested on three authored synthetic document structures: operating instructions, a list of library services, and a passenger notice with repeated text. Before classifying any PaperProof results, the test specified missing, changed, present and repeated passages. It then checked the independent Chrome-produced PDFs with PyMuPDF and compared the app’s per-unit decisions.

| Measure | Observed |
|---|---:|
| Independently specified passage units | 10 |
| Missing or changed passages | 3 |
| Correct defect alerts | 3 |
| False defect alerts | 0 |
| Positive-alert precision | 3/3 |
| Defect recall including abstentions | 3/3 |
| Verification coverage | 8/10 |
| Abstentions | 2 repeated passages |

This targeted test challenges a few known cases. It does not estimate accuracy on arbitrary documents. The separate backend suite tested missing table cells, repeated headings and intentional omissions. A changed numeric value surfaced as impairment. An explicitly excluded unit did not appear as a required omission.

The extension's print-risk signals have a separate standard of evidence. In two synthetic print-rule checks, the monitor signaled both rules. Direct inspection of Chrome's PDFs found one genuine missing passage and one false alarm where a later rule kept the passage visible.

## IRS FAQ regression

The previous expanded and collapsed manual prints were compared with their common approved snapshot. Both original PDF hashes matched. The expanded PDF still had 0 substantive flags, 4 raw warnings associated with controls, and 41 unresolved items. The collapsed PDF still had 2 substantive section flags and 41 unresolved items. Both answer passages appeared in the separately generated PDF, which still had 32 unresolved items and two possible text-addition blocks. These answers came from the approved snapshot’s default export. No adaptive candidate was selected. The release excludes the retained snapshots, PDF uploads and local job records.

## Public webpage demonstrations

Sandboxed current Chrome loaded three permitted public pages in separate temporary contexts. The production inspection script ran in an isolated world with a test receipt bridge. The test restricted requests to the entry host and supported HTML, CSS and scripts. The test did not export or archive these public pages.

| Page | Visible inspection receipt | Sampled nodes | Inspection time |
|---|---|---:|---:|
| IRS FAQ | 10 closed disclosure controls | 500, limit reached | 11.3 ms |
| MDN `beforeprint` | 1 closed disclosure | 139 | 14.4 ms |
| Example Domain | No risk signals in the sample | 15 | 3.4 ms |

These are single-scan observations, independent of native print completeness. They measure the monitor’s JavaScript inspection, excluding navigation and background messaging. [IRS FAQ](https://www.irs.gov/faqs) · [MDN beforeprint](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeprint_event) · [Example Domain](https://example.org/)

## Regression suites

- 32 backend and 9 frozen-protocol Python tests passed. The test client emitted two dependency deprecation notices.
- 5 frontend tests passed and the production build succeeded.
- The original manual capture, redaction and download suite passed in Chromium. Both baseline Chrome browser suites passed, including existing-PDF pairing, original downloads, re-audit and mobile layout.
- The new Chrome labelled-passage test verified missing and changed passages, persistent reviewer decisions, dismissal and restoration, separate regeneration and a highlight backed by actual PDF coordinates.
- The new Chromium extension suite passed activation of approved sites, absence of monitoring on an unapproved site, removal from the allowlist, dynamic disclosure and loading signals, deduplication, sensitive-page screening, restart persistence, search, review, dismissal, deletion and clear-all. It also completed an authenticated export to the actual local service and checked that a stopped service produced an explicit message without creating another audit.
- The extension harness granted its synthetic origins in a temporary manifest to exercise the application without automating Chrome's permission dialog. It used the shipped side-panel document at 380 pixels and checked the installed side-panel path. Native toolbar interaction and the physical Chrome permission dialog were not automated. The app's per-site allowlist and script deregistration were exercised independently.
- The small synthetic page inspected 9 nodes in 2.7 ms. After adding 1,500 nodes, inspection stopped at 500 and took 11.4 ms. These observations exclude DOM layout triggered elsewhere, the browser's process memory and extension startup, and are not a browser-wide performance benchmark. The native Chromium PDF command emitted an `afterprint` receipt. The test did not infer a saved PDF from the receipt.

The v0.2.0 release rerun reproduced the labelled audit, the print-risk false alarm, and the IRS regression. The rerun scanned the 9-node fixture in 5.3 ms and stopped at 500 sampled nodes in 2.4 ms on the larger fixture. [Final checks](../TEST_REPORT.md)

See the [captured screens and browser walkthrough](../presentation/v02/README.md).

## Reproduce the demonstrations

Use the local [setup guide](PROACTIVE_REVIEW.md) and an isolated development backend. The browser-driven demo uses synthetic fixtures and exercises the actual panel document, inbox and backend. For the full Chrome toolbar and permission experience, load the unpacked extension in Chrome and follow the guide.

```powershell
$python = (Resolve-Path application/.venv/Scripts/python.exe).Path
& $python -m pip install -r application/requirements-dev.txt
& $python -B -m pytest -q application/tests/test_backend.py phase3a/test_phase3a.py -p no:cacheprovider
npm.cmd --prefix application test
npm.cmd --prefix application run build
& $python -m playwright install chromium
& $python -B application/extension/tests/test_snapshot.py
& $python -B application/extension/tests/test_assistant.py --screenshots .reproduction/v02-visuals
& $python -B application/tests/v02_validation.py --base http://127.0.0.1:8052 --screenshots .reproduction/v02-visuals
& $python -B application/extension/tests/public_monitoring.py
```
