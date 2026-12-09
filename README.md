# PaperProof

The local `v0.2` development branch adds an opt-in Chrome side panel, review inbox and audited browser export. The published release and the experimental evidence described below are available from the preserved `v0.1.0` tag. [v0.2 installation and workflow](application/PROACTIVE_REVIEW.md) · [Validation](application/V02_VALIDATION.md) · [Screens and demonstration](presentation/v02/README.md)

**Inspect what a webpage loses when it becomes a PDF.** PaperProof is a local research prototype for auditing an existing PDF against a reviewed webpage snapshot and comparing new Chromium exports. It groups potential losses by section and keeps item-level evidence and uncertainty available.

![PaperProof workspace showing a section finding in an existing PDF audit](presentation/06-audit-sections.png)

## Why it exists

The project began on Day 6 of the *7 Days, 7 Challenges* research series. A reported Puppeteer case described a PDF that rendered successfully while omitting content visible in the browser, including portions of a table. Chromium’s documented print-media default, together with print-specific CSS, makes the browser and PDF genuinely different representations. Missing text, covered text and unusable links require different checks. [Puppeteer issue #4647](https://github.com/puppeteer/puppeteer/issues/4647) · [Playwright PDF documentation](https://playwright.dev/python/docs/api/class-page#page-pdf)

## Run locally on Windows

Install CPython 3.14 with the `py` launcher, Node.js 24 with npm, and current stable Google Chrome. From the project root, run:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\application\Start-PaperProof.ps1
```

Open [127.0.0.1:8040](http://127.0.0.1:8040/). Startup installs the pinned packages, builds the interface, and binds to loopback. Live jobs run with Chrome’s browser sandbox enabled and record the browser version. Stop with Ctrl+C. Use `-Port 8042` to choose another port and `-UseExistingBuild` to reuse a build.

To audit an existing PDF, save an approved snapshot of the webpage, upload both files, and review the source preview. Open a flagged section to inspect its individual text, links or table evidence. For a matched pair, **Generate and re-audit a separate PDF** creates a new document from the approved source, checks it again, and reports restored, unresolved and newly visible content. The original remains available from its audit. [Audit workflow](application/PDF_AUDIT.md) · [Chrome extension setup](application/extension/README.md) · [Development regression](application/FINAL_RELIABILITY.md)

To compare exports, choose **Demos**, a UTF-8 HTML file, a saved webpage ZIP, or a public HTTPS address. An explicit required or excluded override creates a separate guided run. The frozen exploratory evaluation used inferred policy only. [Input formats, tests and reproduction](docs/REPRODUCTION.md) · [Local API](application/API.md)

## Architecture and method

![PaperProof application architecture and frozen recovery pipeline](presentation/architecture.svg)

React displays the workspace and FastAPI manages bounded local jobs. Playwright replays an offline source, and PyMuPDF supplies raster and PDF evidence. The application adapter checks the frozen engine hash before executing it. The Research Lab reads the frozen evaluation separately from current jobs.

Adaptive Local Recovery inventories source units and infers required, optional, excluded or uncertain policy. It exports a Chromium baseline and verifies content using structural, visual and functional evidence where supported. Localized diagnoses produce a bounded set of candidate interventions. The engine exports and verifies each candidate from clean state, weighs required gains against losses and unwanted restoration, and retains the default when no candidate qualifies. See the [architecture notes](application/ARCHITECTURE.md) and [frozen method and thresholds](phase2/RESEARCH_PROTOCOL.md).

## Application validation on the IRS FAQ

Two PDFs printed from the IRS FAQ were audited against the same approved snapshot with two answers expanded. Both originals contained all ten question headings and were preserved byte-for-byte.

| PDF | Substantive sections flagged | Unresolved source items | Observed result |
|---|---:|---:|---|
| Expanded original | 0 | 41 | The four original warnings concerned search, keyboard navigation and bulk controls. |
| Collapsed original | 2 | 41 | Both expanded answers were missing. |
| Separate regenerated PDF | 0 | 32 | A fresh audit and direct PDF text inspection confirmed both answer passages. Two text blocks were flagged as possible additions. |

The regenerated PDF came from the approved snapshot’s default export. The adaptive engine retained that export without selecting an intervention. This was a development regression of the application’s audit and regeneration workflow. The underlying IRS snapshot and PDFs are excluded from the release. [IRS regression details](application/FINAL_RELIABILITY.md) · [Audit and regeneration screenshots](presentation/README.md)

## Frozen exploratory evaluation

One frozen run produced **72 primary PDFs across 18 previously unseen documents** (12 synthetic fixtures and six public snapshots). It compared default print, screen media, blanket recovery and adaptive recovery. Independent source and PDF review produced **1,964 blinded unit judgments** before the arms were unmasked. All measured required-content recovery opportunities occurred in synthetic fixtures. The formal independent holdout remains unexecuted.

| Outcome | Default print | Screen media | Blanket | Adaptive |
|---|---:|---:|---:|---:|
| Missing required content recovered | 0/10 | 2/10 | 8/10 | **5/10** |
| Unwanted restoration of excluded content | 0/12 | 10/12 | 10/12 | **4/12** |
| Existing required content preserved | 383/383 | 382/383 | 382/383 | **383/383** |
| Required usable links preserved | 18/18 | 18/18 | 18/18 | 18/18 |
| Documents with critical issues against reviewer reference | 1/18 | 2/18 | 1/18 | 1/18 |

Adaptive reduced unwanted restorations by **60%** compared with blanket recovery, from 10 to 4, while recovering fewer missing required units, 5 versus 8. This was partial support for a narrower advantage. Adaptive missed the original recovery and excluded-restoration thresholds.

Adaptive **positive verification precision** was **200/201 (99.5%)** among positive decisions with known review outcomes. **Verification recall including abstentions** was **200/430 (46.5%)** among aligned reviewer-confirmed positives. The engine abstained on 260/486 aligned units. [Measured results](phase3d/FINAL_METRICS.csv) · [Frozen report](phase3d/FINAL_EXPERIMENTAL_REPORT.md) · [Acceptance criteria](phase3d/ACCEPTANCE_CRITERIA.md) · [Verification analysis](phase3d/VERIFICATION_ACCURACY.md)

![Frozen exploratory comparison across four arms](phase3d/figures/01-exploratory-outcomes.png)

## Inspect a result

| Demo | Observed outcome | Frozen evidence |
|---|---|---|
| Closed disclosure | Adaptive restored two required instructions without restoring the excluded device preference. | [Default PDF](phase3b/sealed-run/pdf/s07__default.pdf) · [Adaptive PDF](phase3b/sealed-run/pdf/s07__adaptive.pdf) · [Comparison](phase3d/figures/03-s07-disclosure.png) |
| Counter trade-off | Blanket exposed the excluded Counter B control. Adaptive kept that control out while restoring the excluded device preference. Counter B’s required instructions remained missing. | [Blanket PDF](phase3b/sealed-run/pdf/s09__blanket.pdf) · [Adaptive PDF](phase3b/sealed-run/pdf/s09__adaptive.pdf) · [Comparison](phase3d/figures/05-s09-counter.png) |
| Print overlay | Required text was extractable from the default PDF but obscured on the page. Adaptive retained the default. Blanket exposed the text. | [Adaptive PDF](phase3b/sealed-run/pdf/s10__adaptive.pdf) · [Blanket PDF](phase3b/sealed-run/pdf/s10__blanket.pdf) · [Comparison](phase3d/figures/06-s10-overlay.png) |

The app can rerun the same synthetic sources locally. [Application and research screenshots](presentation/README.md) · [Release integrity manifest](RELEASE_INTEGRITY.json)

## Limits, related work and reproduction

This is a small exploratory study with one AI-assisted reviewer and a procedurally separated workflow. Live inputs can have missing resources, ambiguous author intent or unverifiable structure. The viewer uses raster evidence and PDF downloads preserve the original bytes. See [research limitations](RESEARCH_LIMITATIONS.md), [application limitations](application/KNOWN_LIMITATIONS.md) and [local security scope](SECURITY.md).

Print cleanup, PDF comparison, format validation, browser capture and visual fidelity all have substantial prior work. PaperProof’s evaluated contribution is the measured selective-recovery trade-off in this exploratory pilot. PaperProof is a working title already used by unrelated projects. [Related work and primary references](RELATED_WORK.md)

Reproduce synthetic runs with the included fixtures and frozen runner. For public webpages, the release provides exact provenance and asset hashes, with instructions for lawful fresh capture. Exact historical rescoring requires the original authorized custody package. [Reproduction guide](docs/REPRODUCTION.md) · [Dependency notices](THIRD_PARTY_NOTICES.md) · [Release and license checklist](RELEASE_CHECKLIST.md)

## Licensing and citation

Shrey Kalpen Soni — PaperProof Research Project. Eligible software is licensed under **AGPL-3.0-only**. Eligible original research materials are licensed under **CC BY 4.0**. AI tools assisted software development and the exploratory evaluation. [Software license](LICENSE) · [Research materials license](LICENSE-RESEARCH.md) · [Attribution and AI disclosure](ATTRIBUTION.md) · [Citation metadata](CITATION.cff)
