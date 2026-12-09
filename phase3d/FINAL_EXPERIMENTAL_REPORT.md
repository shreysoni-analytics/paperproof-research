# PaperProof Phase 3D — Final exploratory evaluation

## Executive summary

**B. Partial support, with a demonstrated narrower advantage.** On 18 exploratory documents, Adaptive Local Recovery recovered **5/10** required units missing from the experimental Chromium default. Blanket recovery recovered **8/10**. Adaptive restored **4/12** visually absent excluded units, compared with **10/12** for blanket and screen media, and retained **383/383** baseline required units. The advantage was selective preservation and fewer unwanted restorations, with a recovery cost. Adaptive fell short of the 90% recovery and 5% excluded-restoration targets. All recovery opportunities in the primary analysis occurred in synthetic fixtures.

## Integrity and scope

The frozen engine, Phase 2 protocol, source package, source annotations, restricted package, masked judgments, reviewer delivery, and prediction seal matched their committed hashes where a prior commitment was supplied. All **72 primary PDF hashes** agreed with the opaque packet and mapped arm. All **18 cases**, **491 annotated identities**, and **1,964 output-unit judgments** joined without a duplicate or missing record. The separate 1,507-unit engine inventory was preserved as a different population.

The source labels froze at 9:09:29 p.m., predictions at 9:19:00 p.m., masked unit judgments at 9:29:01 p.m., and comparative adjudication at 9:31:59 p.m. on December 8, 2026, America/New_York. Times are rounded to seconds. Unmasking followed explicit Phase 3D authorization. The chronology uses file timestamps and reviewer receipts. The reviewer attested to no mapping access or observed contamination. There is no independently timestamped or access-audited chain. The authorized reviewer folders matched by content in the workspace directory named Final Evaluation, with a space in its name. No engine changes or new exports were made. The frozen prediction digest is `e6b4aa9ead62ba92c67acac718f5ca2171a07f643e9c792742abdf6511062fc9`. [Integrity checks](INTEGRITY_CHECKS.json)

## Outcomes and denominators

The primary recovery and retention comparison uses the actual sealed default arm and the final reviewer usability judgments. The excluded-restoration metric uses independent **visible** observations for both baseline and candidate, including visible controls whose actions no longer work. Required usable-link preservation uses the 18 required links with source usability confirmed under the rubric. The comparative layout judgments are preserved against the reviewer’s independent reference PDF.

| Arm | Required recovery | Excluded restoration | Baseline required retention | Required usable links | Critical vs reviewer reference | Uncertain unit judgments |
|---|---:|---:|---:|---:|---:|---:|
| Default print | 0/10 | 0/12 | 383/383 | 18/18 | 1/18 | 43/491 |
| Screen media | 2/10 | 10/12 | 382/383 | 18/18 | 2/18 | 40/491 |
| Blanket | 8/10 | 10/12 | 382/383 | 18/18 | 1/18 | 40/491 |
| Adaptive | 5/10 | 4/12 | 383/383 | 18/18 | 1/18 | 43/491 |

Three required links had unverified source usability and an uncertain usable-content baseline. Their judgments are recorded, and they are outside the known baseline and link denominators. There were **166/1,964** uncertain judgments overall. Candidate uncertainties would remain in known denominators. The observed optimistic and conservative bounds coincide for these four primary pooled metrics. Across all 18 comparisons, the frozen layout file recorded noncritical notes for every arm's 18 documents, with **30 / 34 / 36 / 34** notes in arm order. These include whitespace, reflow, positioning and readability context. The direct arm-to-default PDF page-count change occurred on **0 / 1 / 1 / 0 of 18** documents. Both fixed interventions repaginated p05.

| Stratum | Arm | Recovery | Excluded restoration | Retention | Usable links | Critical vs reference |
|---|---|---:|---:|---:|---:|---:|
| Synthetic | Default / screen / blanket / adaptive | 0 / 2 / 8 / 5 of 10 | 0 / 9 / 9 / 4 of 10 | 95/95 each | 4/4 each | 1 / 1 / 0 / 1 of 12 |
| Public snapshots | Default / screen / blanket / adaptive | N/A in all four | 0 / 1 / 1 / 0 of 2 | 288 / 287 / 287 / 288 of 288 | 14/14 each | 0 / 1 / 1 / 0 of 6 |

The independent reference came from Chrome 158 with a settling delay and different PDF settings. Substituting it for the experimental default changes adaptive recovery to **5/9**, visible excluded restoration to **4/11**, and retention to **382/386** with three uncertain outcomes, a conservative–optimistic range of **382/386 to 385/386**. The three uncertain required endpoints explain those uncertain retentions. The separate frozen evaluator's action-sensitive exclusion calculation gives **4/14** adaptive versus **9/14** plus one uncertain for blanket. This sensitivity is relevant for controls and links whose label prints without a usable action. Both exclusion definitions put adaptive above 5%. [Metrics and strata](FINAL_METRICS.csv) · [Acceptance decisions](ACCEPTANCE_CRITERIA.md)

## Adaptive contribution and costs

Against experimental default, adaptive made five required units newly usable and lost none of the 383 previously usable required units. It also surfaced four excluded units. Against blanket, adaptive spared six visible exclusions, preserved the p02 required citation, and left three recoverable synthetic units unavailable. There was **one critical judgment each for adaptive and blanket** against the reviewer reference. The affected units differ. Adaptive and experimental default share the s11 timing failure, and screen and blanket newly obscure the p02 citation relative to that default. No previously usable required unit became unusable in adaptive.

Adaptive attempted 12 candidates, selected six and retained default bytes in 12 cases. The selected cases were all synthetic. Two selections on already-correct documents introduced excluded content without a required gain. No public snapshot selected a candidate, and no public snapshot offered an adjudicated recovery opportunity against experimental default. [Selected and fallback cases](ADAPTIVE_INTERVENTION_ANALYSIS.md)

| Arm | Total reported stage time | Median per document | PDF pages | PDF bytes |
|---|---:|---:|---:|---:|
| Default print | 23.8298 s | 0.2789 s | 37 | 2,082,087 |
| Screen media | 26.8417 s | 0.2968 s | 39 | 3,328,768 |
| Blanket | 36.0336 s | 0.7665 s | 40 | 3,455,279 |
| Adaptive | 9.0155 s | 0.0086 s | 37 | 2,093,705 |

Fixed timings cover export plus verification. Adaptive timing covers search after default, including fallbacks, and is additional overhead, so its median is not an end-to-end comparison. The full one-shot run took 119.382 s on a 12-logical-CPU Windows host. Candidates added 1,484,506 bytes of PDFs. The three rejected p03 candidates took 6.51 s, about 72% of adaptive search time. The run did not measure peak memory or set a cost-effectiveness threshold. [Per-document timing, pages and bytes](PER_DOCUMENT_COMPARISON.csv)

## Verification and uncertainty

Exact identifier, source locator, kind and content checks aligned **486/491** reviewer units to the engine. The remaining five stayed unaligned. Adaptive verification achieved **200/201** precision among its positive decisions on known review outcomes and **204/210** decision-only accuracy. It abstained on **260/486** aligned units. Against all **430** reviewer-confirmed positive units with reliable alignment, its effective recall was **200/430**, showing the cost of abstention. [Verification analysis](VERIFICATION_ACCURACY.md)

Blanket was the strongest fixed recovery intervention. The paired adaptive-minus-blanket differences were **−3/10** opportunities for recovery and **−6/12** for unwanted restoration. Resampling documents as clusters gave descriptive 95% percentile ranges of **−100 to 0 percentage points** for recovery and **−75 to −20 points** for excluded restoration. The 10 recovery opportunities were spread over five documents. The 12 exclusion opportunities were spread over ten. Of 10,000 resamples, 31 had no recovery denominator and were reported without assigning a zero. CSV Wilson intervals are descriptive unit-level summaries. Adaptive recovery's Wilson range is 23.7–76.3%, and excluded restoration's is 13.8–60.9%. Neither clustered resampling nor a Wilson interval makes this small purposive sample representative. No formal hypothesis or multiplicity-controlled claim is made.

## Scientific conclusion

The clean s07 disclosure recovery and the p02 citation preserved by the fallback show a narrower benefit. Against that benefit, adaptive recovered fewer required units than blanket, restored excluded content in four known opportunities and left a critical timed cue unresolved. Its outcome therefore supports localized recovery as a selective option under some conditions, with no demonstrated overall superiority or public-web recovery advantage.

The exploratory pilot used one AI-assisted reviewer, procedural rather than access-controlled separation, a small purposive sample, incomplete offline dependencies, and uncertain judgments. The formal holdout protocol remains unexecuted. [Limitations](EXPERIMENTAL_LIMITATIONS.md) · [Rendered successes and failures](FAILURE_CASES.md) · [Outcome chart](figures/01-exploratory-outcomes.pdf) · [Paired trade-off chart](figures/02-paired-tradeoff.pdf)

## Reproduce the evaluation

Run `python -B phase3d/evaluate.py` from the workspace using a Python environment with the frozen project. To regenerate the evidence, run `python -B phase3d/render_figures.py --crops-only` using PyMuPDF and `python -B phase3d/render_figures.py` using Matplotlib. The recorded figure tools were PyMuPDF 1.26.7 and Matplotlib 3.10.0. Crops rasterize sealed PDF bytes without rerunning exports. The analysis script verifies commitments first, joins immutable reviewer records and writes result tables in phase3d. The final integrity manifest records the released outputs.
