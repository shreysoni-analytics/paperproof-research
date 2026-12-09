# Verification accuracy against aligned reviewer units

## Alignment and scoring

There are 1,507 engine-inventoried source units and 491 independently annotated source units. Of the reviewer units, **486/491** align with the engine at the exact case, ID, locator, kind and narrowly normalized source content. Links additionally require the same recorded target. Cells require matching table, row and column, with span equality where the reviewer schema records spans. The synthetic schema calls its one-based column `column_index` and the public schema uses `cell_index`. Equivalent recorded fields are reconciled without changing either source file. This is identity alignment and does not validate table-relationship detection.

Five units were excluded from verification scoring: three lack an engine inventory identity (two p01 and one p03), one p02 link has no verified target for alignment, and s11 uses the same locator for the interim message and the adjudicated confirmed cue. Public alignment is **362/366**, synthetic **124/125**. The excluded units remain in final output adjudication. The aligned units account for **486/1,507** of the engine inventory. The remaining engine units have no accuracy label.

Positive means usable and present under the frozen review. A verified engine label is a positive prediction, a failed label a negative prediction and an uncertain label an abstention. Reviewer uncertainty is neither positive nor negative. Conditional statistics require a decision from both. Overall recall counts engine abstentions on reviewer-confirmed positives as missed positives. No uncertainty is reclassified as a true negative.

| Arm | TP | FP | TN | FN | Precision | Recall on decisions | Recall with abstentions | Accuracy on decisions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 191 | 1 | 4 | 5 | 191/192 | 191/196 | 191/421 | 195/201 |
| Screen | 199 | 0 | 7 | 29 | 199/199 | 199/228 | 199/431 | 206/235 |
| Blanket | 204 | 0 | 6 | 29 | 204/204 | 204/233 | 204/436 | 210/239 |
| Adaptive | 200 | 1 | 4 | 5 | 200/201 | 200/205 | 200/430 | 204/210 |

| Arm | Engine abstentions on aligned units | Reviewer uncertainty on aligned units | Verified prediction coverage on reviewer-decided units | Reviewer-confirmed verified coverage |
|---|---:|---:|---:|---:|
| Default | 269/486 | 42/486 | 192/444 | 191/444 |
| Screen | 226/486 | 39/486 | 199/447 | 199/447 |
| Blanket | 222/486 | 39/486 | 204/447 | 204/447 |
| Adaptive | 260/486 | 42/486 | 201/444 | 200/444 |

In adaptive public snapshots, the decision confusion matrix is **130 TP, 0 FP, 2 TN, 4 FN**, and the engine abstains on **211/362** aligned units. It confirms **130/318** reviewer-present units. In adaptive synthetic fixtures it is **70 TP, 1 FP, 2 TN, 1 FN**, with **49/124** abstentions and **70/112** reviewer-present units confirmed. Corresponding stratified rates for the other arms are in the CSV.

The high conditional precision coexists with sparse negatives and many abstentions. In adaptive, **225/430** reviewer-positive units triggered abstentions and **5/430** received explicit negative findings. On s09, the same false-positive control identity occurs in default and adaptive: the engine matches the “Counter A” prefix in the heading when the reviewer-confirmed tab is absent. The visible p02 citation supplied an opposite warning: the preserved default PDF contained complete text, but a parenthesized URL interrupted the exact text match and the engine abstained. In s10, the raster check correctly saw no visible ink under the overlay even though the glyphs existed in PDF extraction. It did not trigger a recovery action. S11 remains an alignment exclusion: the engine verified a visible pending message, and the target judgment concerns the confirmed cue.

These statistics use a single reviewer, a purposively annotated subset and repeated outputs per document. The small number of negatives, unresolved judgments and selective decisions limit any accuracy claim beyond these matched units. [Identity-level alignment](VERIFICATION_ALIGNMENT.csv) · [Pooled and stratified accuracy](FINAL_METRICS.csv)
