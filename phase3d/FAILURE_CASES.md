# Failure cases and rendered evidence

The figures are direct crops rasterized from the original sealed PDFs. [Crop coordinates, arm names and source PDF hashes](figures/EVIDENCE_SOURCES.json)

| Case | Measured result | Evidence |
|---|---|---|
| s10, diagnostics overlay | Default and adaptive retain the occlusion over both required units. Screen and blanket display the lot and receiver. The verifier correctly found structural text but no attributable raster ink in default. Adaptive generated no candidate. | [Default, blanket and adaptive](figures/06-s10-overlay.png) |
| s11, asynchronous schedule | Default omits the required cue. Adaptive displays a pending message that the engine counted as a gain. Blanket displays the confirmed cue. The comparative frozen review records this same critical affected unit in default, screen and adaptive. The reviewer reference had a settling delay, so timing attribution remains unresolved. | [Default, blanket and adaptive](figures/07-s11-timing.png) |
| s09, counter tabs and preference | Adaptive restored an excluded preference and neither required Counter B unit. It avoided restoring the two excluded tabs which blanket displayed. The default and adaptive verifier also mistook heading text for the absent Counter A tab. | [Default, blanket and adaptive](figures/05-s09-counter.png) |
| s04 and s08, excluded controls | Each selection restored an excluded unit with no required gain. The optimizer accepted these as apparent gains using the inferred policy. | [Per-document decisions and outcomes](PER_DOCUMENT_COMPARISON.csv) |
| s02, overflow and sync notice | Three previously inaccessible required units were recovered. The same selected candidate also restored an excluded sync notice. | [Paired outcomes](PER_DOCUMENT_COMPARISON.csv) |
| p02, public citation | Screen and blanket show a painted footer over the required amendment citation. The glyphs remain extractable, but the review found no readable citation in those outputs. Adaptive retained the readable default. | [Default, blanket and adaptive](figures/04-p02-citation.png) |
| s07, positive control for local recovery | Targeted disclosure expansion restored two required instructions without additional excluded material. | [Default and adaptive](figures/03-s07-disclosure.png) |

The largest missed observable recovery in adaptive was s10. The s11 result supplies the clearest evidence that a change accepted by the engine may verify a source state different from the reviewer’s target, leaving a critical omission unresolved.
