# Adaptive intervention analysis

## Selected outputs

The table uses paired independent judgments against the experimental default. A trace-level estimated gain is an engine claim. Observable content and policy outcomes are the reviewer’s findings.

| Case | Selected action(s) and search cost | Reviewer result |
|---|---|---|
| s02 | Local display override and overflow removal, 3 candidates, 0.818 s | **Mixed improvement.** Recovered all three clipped instructions and also restored one excluded sync notice. An overflow-only candidate existed, but the preregistered one-shot run did not adjudicate unselected candidates. |
| s04 | Local display override, 1 candidate, 0.301 s | **Worsened.** Restored excluded weather-widget text with no required recovery opportunity. |
| s07 | Expand native disclosure, 1 candidate, 0.271 s | **Improved.** Recovered both required instructions and restored no excluded unit. |
| s08 | Local display override, 1 candidate, 0.276 s | **Worsened.** Printed an excluded device-shortcut instruction on a document with no known baseline loss. |
| s09 | Local display override, 1 candidate, 0.257 s | **Worsened against default.** Printed an excluded remembered-selection prompt and left both required Counter B units missing. Blanket printed three exclusions here and adaptive printed one. |
| s11 | Local visibility override, 1 candidate, 0.256 s | **No material scored improvement.** The visible pending message replaced omission of the cue. The correct cue remained absent and the same affected unit retained its critical status against the independent reference. Blanket displayed the settled cue. |

The accepted trace gains in s04, s08 and s09 were excluded units under the frozen reviewer policy. The s02 trace counted four gains, one of which was the excluded notice. The s11 trace counted a pending state as a gain at the correct locator. All four discrepancies are material to interpreting the selector as a policy-aware optimizer.

## Default retained

The 12 fallbacks kept identical default bytes. Eleven of these had no known baseline required loss. The judgments support preserving those outputs for the measured policy, within remaining source-link and scope uncertainty. Their individual dispositions are listed below.

| Fallback cases | Disposition |
|---|---|
| p01, p04, p05, p06 | No known required baseline loss. The p01 required event link had unresolved source usability. Keeping default did not create a measured loss. |
| p02 | Default preserved the required citation. Screen and blanket introduced footer occlusion. Retention was beneficial. |
| p03 | Retained all known required units and avoided the visible printing control restored by the fixed interventions. All three adaptive candidates were rejected. |
| s01, s03, s05, s06, s12 | No known required baseline loss. The unchanged output avoided unnecessary intervention. |
| s10 | **Missed opportunity.** Both required units were detected as visually occluded. No adaptive candidate was exported. The blanket and screen PDFs visibly recovered both. |

Across all 13 documents with no known required baseline loss, adaptive changed **2/13** (s04 and s08), restoring an exclusion in each, and kept the other **11/13**. Four selections occurred on documents with baseline loss. Only two selections produced any required recovery.

## Paired contribution

- **Against default:** five required units became present and zero previously present required units were lost. Four excluded units became visible and no previously visible excluded unit disappeared.
- **Against blanket:** six excluded units present under blanket were absent under adaptive. All four adaptive exclusions were also visible under blanket. Adaptive uniquely preserved the p02 required citation, while blanket uniquely recovered three required units: two in s10 and one in s11. In the recovery denominator, this is a loss of three opportunities versus blanket. On total required presence there are two fewer verified-by-review units after accounting for p02.
- **Critical layout:** adaptive and blanket each had 1/18 critical judgments against the independent reviewer reference, on different documents. Adaptive had zero newly affected document IDs relative to experimental default and blanket had one. Adaptive did not resolve the default's critical s11 omission.
- **Cost:** 12 candidates added 9.0155 s of reported search and 1,484,506 bytes of candidate PDFs. The unchanged p03 result consumed 6.51 s. The benefits in s07 and p02 support a narrower use case, while additional search did not produce greater recovery than blanket in this pilot.

[Per-document CSV](PER_DOCUMENT_COMPARISON.csv) · [Disclosure evidence](figures/03-s07-disclosure.png) · [Policy failure evidence](figures/05-s09-counter.png)
