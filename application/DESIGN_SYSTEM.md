# PaperProof product design

The document symbol combines a folded page, inspection marks, and a sightline. The SVG wordmark and square symbol share the same proportions in the introduction, workspace, demonstration gallery, and Research Lab.

## Visual system

| Element | Treatment |
|---|---|
| Color | Warm off-white and ink for editorial pages. Charcoal around the live canvas. Chartreuse for primary actions and selected controls. Green, ochre, and brick indicate finding types. |
| Typography | Locally available Segoe UI with an Arial fallback for controls and findings. Palatino and Georgia give the introduction and research headings an editorial treatment. The application requests no remote fonts. |
| Structure | Thin rules establish hierarchy. The workspace has a compact header and collapsible rails around a single scrolling comparison surface. The published study and archived examples have more reading space. |
| Interaction | Visible keyboard focus, named tool controls, semantic search and policy filters, and plain status text. Theme choice persists locally. PDF page images preserve their original colors. |

## Reviewing documents

- **Workspace.** Add a local HTML file, saved ZIP or public HTTPS URL, or run a demonstration. Existing and guided runs remain in the project history.
- **Canvas.** Compare default with adaptive or blanket when available. Switch between two panes and a single page, choose fit width or fit page, hide the surrounding rails for focus, or enter browser full screen. Download buttons serve the original PDF artifacts. The visible page is a raster preview.
- **Findings.** Filter policy and verification separately. Select a source item to open its explanation. When available, the matched rectangle appears over the appropriate PDF page. The overlay is a viewer aid. Technical evidence includes the engine observations, source path and candidate details.
- **Policy.** Use the evidence panel for individual changes, or select filtered items and apply a bulk policy. A guided run uses the current snapshot and keeps the preceding export in history. It lies outside the frozen exploratory evaluation.
- **Capture.** If the page may differ from what the user intended, the initial workspace view foregrounds the offline source preview and offers an upload alternative. The application has separate labels for capture, export execution, verification and recovery. [Capture-quality rules](CAPTURE_QUALITY.md)

| Shortcut | Action |
|---|---|
| Left / right arrow | Change the page for both outputs. |
| Plus / minus | Change synchronized zoom. |
| `0` | Reset to fit width. |
| `F` | Toggle full screen. |

Shortcuts apply when the PDF comparison is active and a text field or control does not have focus.

## Data and implementation

- The landing and demonstration gallery show verified page renders from the archived experiments. The demonstration gallery also includes fresh offline previews of the original synthetic source HTML. See [asset provenance](public/evidence/provenance.json).
- The workspace computes explanatory labels from the existing verifier state, source policy, and recorded interventions. When the engine could not align a location, the finding remains in the inspector instead of placing a mark on the PDF. Present, impaired and uncertain outcomes reflect available evidence.
- The Research Lab loads the preserved aggregates, comparison data and original limitations from the existing research API. Its charts retain their denominators, the synthetic scope and the unexecuted formal holdout disclosure.
- Capture-quality diagnostics add source context to job and report responses. Job-status reads also retry brief Windows sharing errors during atomic replacement. Both changes sit in the application adapter. The offline route restrictions, frozen engine, archive bytes and experimental results retained their existing checksums.
