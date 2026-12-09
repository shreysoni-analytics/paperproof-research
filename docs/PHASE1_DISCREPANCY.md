# Phase 1 working-copy discrepancy

| Artifact | SHA-256 |
|---|---|
| `pilot.py` from the verified Phase 1 ZIP and separate audit reproduction copy, byte identical | `ffdd934fa83d74ec36ff6318733c637448ec6715f3fef78578fd149a368aa464` |
| Local Phase 1 working copy of `pilot.py` | `9a6edf3b71eb9a8b01adc631ba121c05be2eec583606bc611206c5776976164b` |

The working copy adds an `import_module` import, adds an import-resolution type-ignore comment to the Playwright import, and replaces `import fitz` with a dynamic `fitz` import and a fallback to `pymupdf` on `ImportError`. In the export loop it stores `case['html']` in a local variable, asserts it is a string, and passes the same value to `write_text`. The exact line-level changes are in [the unified diff](PHASE1_PILOT.diff). The mismatch persists after normalizing line endings.

The fallback can change startup behavior when an environment lacks `fitz`. The assertion can change the error for a malformed fixture. Neither change changes the eight authored fixture values, six export configurations, expected units, selection rules, or metric calculations. Both copies passed the 10-test Phase 1 suite, including independent extraction and recomputation on all 48 retained PDF outputs. The historical receipt matched the other 800 files, including the experimental outputs. There is no evidence of a change to the reported Phase 1 observations. Phase 3D used a separately frozen engine and preserved source and prediction receipts.

The working copy, verified archive, audit reproduction and historical outputs were left intact. Version-history provenance for the working-copy edits was unavailable. The working-copy script is outside the public execution tree.
