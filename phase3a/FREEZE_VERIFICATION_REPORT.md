# PaperProof Phase 3A freeze verification

**READY for one-shot independent holdout evaluation under the documented isolation and reference-runtime requirements.** Phase 3A used development smoke cases and manufactured workflow failures. No final holdout source set or final labels were constructed, opened or evaluated.

## Frozen source and environment

The released execution manifest contains 22 files. Twelve accepted Phase 2A and Phase 2B implementation modules were copied byte-for-byte, including the source inventory, structural/visual/functional verification, policy inference, diagnosis, DOM and intervention scripts, and adaptive candidate planner and selector. The fixed-arm preparation function was copied as an exact Python source segment and its abstract syntax tree was checked against the Phase 2A implementation. The original optimization weights, identity, visibility and policy thresholds, raster budget, replay controls and candidate-search limits remain in the accepted source bytes. No acceptance threshold changed.

The runtime lock records Python 3.14.6, Windows 11 build 26300 AMD64, Playwright 1.57.0, Chromium Headless Shell 143.0.7499.4 build 1200, PyMuPDF 1.26.7, and the transitive Playwright dependencies. Preflight checks the reference platform, 609 installed package payloads, 290 headless browser payloads, four system fonts and the launched browser version. Other system font fallback can vary outside the reference VM image. No Git HEAD was available in this workspace, so the identifier is recorded as null. The SHA-256 manifest identifies the source freeze.

- Frozen engine manifest SHA-256: `f2cecba1dec119845216a8bf176f32df4b557589ac6d5f62a6f7692f3853916a`
- Original protocol SHA-256: `1641522d49cf02694a048c34d90e790940a4f3f29dac14106400f3aeb3686fa3`
- The three ZIP checksums and file counts are in [the release receipt](release/RELEASE_SHA256.json).

## Preserved research

The first Phase 3A checkpoint hashed 801 prior files. A second pass confirmed every checkpoint hash. It also checked the original Phase 1 archive and all 67 manifest entries, both 48-PDF Phase 1 inventories, the three frozen Phase 2A runs and all 162 corresponding PDF hashes, the 30 captured snapshot payloads, the original protocol and source-plan commitments, the Phase 2A frozen prediction digest, and all 286 Phase 2B delivery manifest entries. Runtime caches and generated Python caches were outside the historical research checkpoint. Runtime payloads relevant to the new release have their own lock.

## Verification results

| Check | Result |
|---|---|
| Phase 1, Phase 2A, Phase 2B and Phase 3A tests | **37 passed** in 9.83 seconds: 10, 9, 9 and 9 respectively |
| Staged and final official engine manifests | Same digest and verified contents |
| Standalone smoke from the extracted release ZIP | All 12 arm slots recorded, 8 PDFs, 8 PNG renders, 3 intentional export failures and 1 blocked adaptive slot |
| Temporary mock evaluation of that sealed smoke run | Missing annotations and technical failures retained. Coverage decision correctly inconclusive |
| Neutral handoff ZIP | Seven allowed protocol, rubric, sampling, instruction and schema files. No development material, predictions, code, weights or example outcomes |

The smoke test used the previously developed mixed example, a small local replay with an external stylesheet supplied by its offline source manifest, and a local navigation failure. I visually checked the default and adaptive PDFs for the mixed example and the rendered stylesheet replay. The exact frozen PDFs were handed to the masked review workflow, a separate mock label file was added only after the smoke seal, and the evaluator verified the committed prediction and engine digests before reading it. These checks exercise the package and custody protocol. Actual label isolation depends on the separate execution account or VM, as required in the procedure.

## Infrastructure changes

The standalone wrapper accepts source-only snapshots, uses the existing four arms, and explicitly records inventory, export, verification, evidence-rendering or adaptive prerequisite failures. It adds canonical JSON contracts, artifact hashing, a one-shot output directory, PDF renders and receipts. The independent evaluator adds missing-case and failed-artifact accounting, masked export IDs, seal binding and deterministic paired summaries. It retains human judgments on deliverable PDFs even where automated verification failed or abstained. Outcome scoring retains known denominators, distinguishes unknown baselines, reports N/A when a denominator is zero and uses the unchanged conservative rule for uncertain excluded-unit outcomes.

No defect in the accepted recovery algorithm was fixed. Pre-freeze infrastructure work tightened path checks and rejected unexpected files or manifest fields, kept runtime artifacts and evaluator files separate, and ensured that adjudicated labels bind to both the frozen engine and prediction receipts. The smoke test's deliberate failure was preserved as a test outcome rather than repaired or excluded.

[Regression log](verification/regression.log) · [Extracted-release smoke log](verification/release-smoke.log) · [Historical checkpoint](HISTORICAL_SHA256.json) · [Blind evaluation procedure](BLIND_EVALUATION_PROCEDURE.md)
