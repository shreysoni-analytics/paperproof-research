# Setup and reproduction

Start the local application from the repository root with the [README command](../README.md#run-locally-on-windows). First-time setup downloads dependency packages. Install and update Google Chrome through its normal distribution. The app’s raster viewer retains working PDF downloads. Saved webpages can be uploaded as a ZIP containing an `index.html` or one unambiguous HTML file and relative assets, or as one case adhering to the [source-only schema](../phase3a/execution/source-collection.schema.json). Public URL capture uses static public HTTPS resources with scripts disabled.

## Application and engine checks

Use a second PowerShell session with the app running. Run from the project root.

```powershell
$paperproofPython = (Resolve-Path .\application\.venv\Scripts\python.exe).Path
& $paperproofPython -m pip install -r application/requirements.lock -r application/requirements-dev.txt
& $paperproofPython -B -m pytest -q application/tests/test_backend.py -p no:cacheprovider
& $paperproofPython -B -m pytest -q phase3a/test_phase3a.py -p no:cacheprovider
npm.cmd --prefix application test
npm.cmd --prefix application run build
& $paperproofPython -B application/tests/browser_e2e.py --screenshots .reproduction/screenshots
& $paperproofPython -B application/tests/practical_browser.py --base http://127.0.0.1:8040 --screenshots .reproduction/audit
& $paperproofPython -m playwright install chromium
& $paperproofPython -B application/extension/tests/test_snapshot.py
& $paperproofPython -I -B phase3a/execution/blind_run.py --verify-engine
& $paperproofPython -B docs/verify_release.py
```

If the application uses a custom port, pass `--base http://127.0.0.1:8042` with the port you picked. Browser tests submit actual jobs. For an empty history use a fresh `PAPERPROOF_DATA` directory before starting the server. The release verifier validates its public manifest, the included input and evidence subset, and the frozen report hashes. The original full prediction seal references custody files intentionally absent from the release.

The existing-PDF browser test uses a generated synthetic pair and checks that the uploaded bytes stay identical, that the new PDF is re-audited and that its download matches the new fingerprint. The separate manual-pair script accepts authorized local job directories. Third-party job evidence is kept outside the release.

## Re-execute the synthetic fixtures

The historical collection manifest is included verbatim so the application can verify demonstration sources. The public `Engine_Input` folder has only the synthetic asset bytes. Prepare a standalone synthetic-only source tree before using the strict runner. Use a separate reproduction environment with the host, exact Python, package payloads, browser payloads, and fonts described in `phase3a/execution/RUNTIME.json`. The frozen research browser predates security updates. Run it offline on trusted fixtures in a dedicated environment. Byte-identical newly rendered PDFs are not promised because timestamps and environment can differ.

```powershell
py -3.14 -m venv .reproduction/frozen-venv
$frozenPython = (Resolve-Path .reproduction/frozen-venv/Scripts/python.exe).Path
& $frozenPython -m pip install -r phase3a/execution/requirements.lock
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location).Path '.reproduction/browsers'
& $frozenPython -m playwright install chromium
& $frozenPython -B docs/prepare_synthetic.py .reproduction/synthetic
$engineDigest = 'f2cecba1dec119845216a8bf176f32df4b557589ac6d5f62a6f7692f3853916a'
& $frozenPython -I -B phase3a/execution/blind_run.py --expected-engine-digest $engineDigest --sources .reproduction/synthetic --out .reproduction/synthetic-run
& $frozenPython -I -B phase3a/execution/seal_predictions.py .reproduction/synthetic-run
```

Use new directories for each invocation. The 12 known fixtures support repeatability checks. The resulting 48 planned exports constitute a separate reproduction run and cannot substitute for the 18-document historic experiment. Keep source annotations and reviewer judgments outside the execution directory. The frozen evaluator supports annotation translation and separate scoring. The published script and protocol describe those steps. [Blind evaluation procedure](../phase3a/BLIND_EVALUATION_PROCEDURE.md) · [Neutral reviewer rubrics](../phase3a/reviewer/LAYOUT_AND_LINK_RUBRIC.md)

## Public webpage snapshot provenance

The original manifest retains entry URLs, requested resource URLs, MIME types, relative paths and exact SHA-256 for the six historical site captures. Site policy was assessed for the composite bundles. Original page text may have different rights from a site template, fonts, photographs, marks and embedded assets. All six composite snapshots, their PDFs and raster crops are omitted. [Historical source manifest](../Engine_Input/collection.json) · [USAGov copyright guidance](https://www.usa.gov/government-copyright/)

| Case | Entry | Relevant publisher guidance |
|---|---|---|
| p01 | [Copyright Office NewsNet 1050](https://www.copyright.gov/newsnet/2024/1050.html) | [Copyright Office legal terms](https://www.copyright.gov/about/legal.html) |
| p02 | [Copyright Office regulation page](https://www.copyright.gov/title37/202/37cfr202-1.html) | [Copyright Office legal terms](https://www.copyright.gov/about/legal.html) |
| p03 | [Federal Reserve FAQ](https://www.federalreserve.gov/faqs/money_12845.htm) | [Board disclaimer and non-Board asset terms](https://www.federalreserve.gov/disclaimer.htm) |
| p04 | [RFC 20](https://www.rfc-editor.org/rfc/rfc20.html) | [IETF Trust reproduction guidance](https://trustee.ietf.org/about/faq/) |
| p05 | [NIST SI prefixes](https://www.nist.gov/pml/owm/metric-si-prefixes) | [NIST copyrights and disclaimers](https://www.nist.gov/copyrights-disclaimers) |
| p06 | [National Archives Declaration transcript](https://www.archives.gov/founding-docs/declaration-transcript) | [National Archives privacy and use policies](https://www.archives.gov/global-pages/privacy.html) |

For permitted private reproducibility work, visit the listed official URL and follow current publisher policies and rate limits. Save the HTML response and required permitted CSS, images and fonts on your own machine, or use an authorized archive copy. Record the final URL, timestamp, browser, original request URLs and per-file digests. Place only permitted bytes in a fresh `assets` folder, and build a new `collection.json` using the matching MIME and digest entries from the schema. Do not bypass access controls or replay scripts. Run the frozen engine in its own session. A fresh capture with a different digest is a different source, even when the URL matches. To verify the exact historical inputs, compare authorized copies to the historical collection manifest.

Exact Phase 3D rescoring requires the original source and prediction seals, arm mapping, and authorized adjudication materials in separate custody. These files and the public-site imagery do not ship in this repository. The frozen [exploratory evaluator](../phase3d/evaluate.py) and [final report](../phase3d/FINAL_EXPERIMENTAL_REPORT.md) are intact. Some links within frozen reports refer to these custody-side records. Published aggregate data remains independently inspectable in the [metric CSV](../phase3d/FINAL_METRICS.csv).
