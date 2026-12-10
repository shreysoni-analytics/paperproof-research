# PaperProof

**Spot webpage content that may disappear in print.** PaperProof’s Chrome extension inspects sites you opt in to and flags risks such as closed disclosures, print styles that hide content, and clipped sections. The side panel shows what it found, and a local inbox lets you review earlier findings.

Use **Save with PaperProof** to generate and audit a PDF from an approved snapshot, or compare a PDF you already saved. PaperProof Review groups findings by section, shows the supporting evidence, and lets you generate and re-audit a separate PDF while keeping the original bytes. [v0.2.0 release](https://github.com/shreysoni-analytics/paperproof-research/releases/tag/v0.2.0) · [Screenshots and Chrome walkthrough](presentation/v02/README.md)

<img src="presentation/v02/01-chrome-side-panel.png" width="306" alt="PaperProof's Chrome side panel showing two potential print risks, each explicitly marked as having no PDF comparison">

## What a finding means

- **Potential print risk** comes from page structure or CSS. A later print rule may preserve the flagged passage. A quiet scan can miss a problem.
- **PDF audit finding** comes from a comparison with an actual PDF. PaperProof surfaces missing or impaired evidence, including changed values. An unmatched passage may reflect extraction trouble. Review the rendered PDF before recording **Confirm loss after review**.
- **Native Chrome print cue** indicates that Chrome signaled preview or printing. It cannot verify a save or read the resulting file. Select the PDF in the local app to audit it.

![PaperProof Review showing a missing passage, a changed value, and the source evidence](presentation/v02/04-section-evidence.png)

## Why it exists

The project began on Day 6 of the *7 Days, 7 Challenges* research series. A reported Puppeteer case described a PDF that rendered successfully while omitting content visible in the browser, including portions of a table. Chromium’s documented print-media default, together with print-specific CSS, makes the browser and PDF genuinely different representations. Missing text, covered text and unusable links require different checks. [Puppeteer issue #4647](https://github.com/puppeteer/puppeteer/issues/4647) · [Playwright PDF documentation](https://playwright.dev/python/docs/api/class-page#page-pdf)

## Install and pair on Windows

Install current stable Google Chrome, CPython 3.14 with the `py` launcher, and Node.js 24 with npm. Download or clone the release, then open `chrome://extensions`, enable **Developer mode**, and **Load unpacked** from `application/extension`. Pin the extension. For an existing unpacked installation, reload it from that page.

1. Open the PaperProof toolbar icon on a public HTTPS page. Choose **Monitor this site** and approve that specific site in Chrome. You can pause monitoring or revoke access from the side panel.
2. For audited exports, copy the extension ID from **Monitoring and privacy**. Run the following from the project root, replacing the example argument.

   ```powershell
   powershell.exe -ExecutionPolicy Bypass -File .\application\Start-PaperProof.ps1 -ExtensionId '<your-extension-id>'
   ```

3. In **Local app connection**, enter the app port (default 8040) and the session key printed in the terminal. Select **Pair local app**. Choose **Review and save a PDF** from the side panel, review and approve the snapshot, then select **Save with PaperProof**.

To work with files only, start the app without `-ExtensionId`, open [127.0.0.1:8040](http://127.0.0.1:8040/), and upload an approved snapshot and your PDF. **Generate and re-audit a separate PDF** is available for a matched pair. [Complete installation, pairing and upgrade guide](application/PROACTIVE_REVIEW.md) · [Existing-PDF workflow](application/PDF_AUDIT.md)

To compare exports, choose **Demos**, a UTF-8 HTML file, a saved webpage ZIP, or a public HTTPS address. An explicit required or excluded override creates a separate guided run. The frozen exploratory evaluation used inferred policy only. [Input formats, tests and reproduction](docs/REPRODUCTION.md) · [Local API](application/API.md)

## Architecture and method

```mermaid
flowchart LR
    A["Approved site in Chrome"] --> B["Opt-in inspection"]
    B --> C["Side panel and local inbox"]
    A --> D["User reviews and approves a snapshot"]
    D --> E["Paired localhost app"]
    E --> X["Offline Chromium export"]
    X --> F["PDF verification"]
    G["Uploaded PDF and approved snapshot"] --> F
    F --> H["PaperProof Review"]
    H -->|"Optional regeneration and re-audit"| X
```

Automatic monitoring keeps risk metadata in the Chrome profile. Only a user-approved snapshot goes to the paired loopback app. FastAPI manages bounded local jobs, Playwright replays the snapshot offline, and PyMuPDF supplies the PDF evidence. The app verifies the frozen engine hash before it runs. The Research Lab loads archived results separately. [Application architecture](application/ARCHITECTURE.md) · [Engine diagram](presentation/architecture.svg) · [Capture and pairing privacy](application/extension/PRIVACY.md)

Adaptive Local Recovery inventories source units and infers required, optional, excluded or uncertain policy. It exports a Chromium baseline and verifies content using structural, visual and functional evidence where supported. Localized diagnoses produce a bounded set of candidate interventions. The engine exports and verifies each candidate from clean state, weighs required gains against losses and unwanted restoration, and retains the default when no candidate qualifies. See the [architecture notes](application/ARCHITECTURE.md) and [frozen method and thresholds](phase2/RESEARCH_PROTOCOL.md).

## v0.2.0 validation

**User-reported manual acceptance:** The user reported successful checks of automatic monitoring, the Chrome side panel, PaperProof Review, audited export, and inbox persistence.

The PDF-audit check found all **3 known defects** in **10 authored passages**, with **0 false defect alerts** and **2 abstentions** on repeated passages. Verification coverage was **8/10**. In a separate two-case print-risk check, the monitor raised **one true alert and one false alarm**. A later print rule kept the passage visible in the false-alarm case. These are targeted checks. [Validation and test methods](application/V02_VALIDATION.md)

### IRS FAQ replay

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

The monitor samples the page and its accessible CSS. It can miss content in frames, shadow DOM, or areas outside the sample. A PDF generated from a sanitized snapshot can differ from Chrome’s native print of the original page. The verifier can abstain on repeated text, complex geometry, or weak PDF evidence. The local backend is designed for a single user. [Practical limitations](application/PROACTIVE_REVIEW.md#known-limits) · [Security](SECURITY.md)

This is a small exploratory study with one AI-assisted reviewer and a procedurally separated workflow. Live inputs can have missing resources, ambiguous author intent or unverifiable structure. The viewer uses raster evidence and PDF downloads preserve the original bytes. See [research limitations](RESEARCH_LIMITATIONS.md), [application limitations](application/KNOWN_LIMITATIONS.md) and [local security scope](SECURITY.md).

Print cleanup, PDF comparison, format validation, browser capture and visual fidelity all have substantial prior work. PaperProof’s evaluated contribution is the measured selective-recovery trade-off in this exploratory pilot. PaperProof is a working title already used by unrelated projects. [Related work and primary references](RELATED_WORK.md)

Reproduce synthetic runs with the included fixtures and frozen runner. For public webpages, the release provides exact provenance and asset hashes, with instructions for lawful fresh capture. Exact historical rescoring requires the original authorized custody package. [Reproduction guide](docs/REPRODUCTION.md) · [Dependency notices](THIRD_PARTY_NOTICES.md) · [Release and license checklist](RELEASE_CHECKLIST.md)

## Licensing and citation

Shrey Kalpen Soni — PaperProof Research Project. Eligible software is licensed under **AGPL-3.0-only**. Eligible original research materials are licensed under **CC BY 4.0**. AI tools assisted software development and the exploratory evaluation. [Software license](LICENSE) · [Research materials license](LICENSE-RESEARCH.md) · [Attribution and AI disclosure](ATTRIBUTION.md) · [Citation metadata](CITATION.cff)
