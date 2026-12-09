# Release checklist

Repository name **`paperproof-research`**.

Description **A research-backed document integrity prototype for detecting information loss during webpage-to-PDF conversion, auditing existing PDFs, and evaluating selective recovery strategies.**

## Included

- [x] Isolated public source tree with application, pinned research engine and evaluator, tests, original protocol, measured results, and Windows startup.
- [x] Synthetic fixture assets and representative original PDFs with independent historical hashes. The third-party webpage bundles are represented by provenance and exact historical digests.
- [x] Actual release-candidate browser screenshots, frozen figures, and architecture diagram.
- [x] Local security scope, research limitations, related work, Phase 1 discrepancy, and reproduction instructions.
- [x] Existing-PDF section audit, Chrome capture extension and independently checked regeneration workflow.
- [x] Release file inventory and SHA-256 verifier. The Git attributes preserve research bytes on checkout.

## Before a public push

- [x] Record approval for AGPL-3.0-only software, CC BY 4.0 research materials and public release. [License scope and dependency notices](THIRD_PARTY_NOTICES.md)
- [x] Record project attribution, citation and AI assistance. [Attribution instructions](ATTRIBUTION.md) · [Citation metadata](CITATION.cff)
- [x] Verify the exact files intended for Git against the refreshed release integrity manifest. [Verification report](TEST_REPORT.md)
- [x] Select the authorized GitHub publication account `shreysoni-analytics`. PaperProof remains a working title.

The initial release tag is `v0.1.0`. Verify the public repository and tag without authentication and confirm that GitHub Issues is enabled. [Initial GitHub release](https://github.com/shreysoni-analytics/paperproof-research/releases/tag/v0.1.0) · [Security policy](SECURITY.md)
