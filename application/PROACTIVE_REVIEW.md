# PaperProof v0.2.0 setup and workflow

PaperProof adds an opt-in Chrome side panel and a local review inbox. They distinguish page risks from audit evidence. A completed print or a browser event gives no information about the contents of a saved PDF. Use the existing-PDF workflow for a file you saved, or approve a snapshot for an audited PaperProof export.

## Install locally

1. Download the [v0.2.0 GitHub release](https://github.com/shreysoni-analytics/paperproof-research/releases/tag/v0.2.0) or check out the `v0.2.0` tag. Install current Google Chrome, CPython 3.14 with `py`, and Node.js 24.
2. Open `chrome://extensions`, enable Developer mode, and load `application/extension` unpacked. Reload an existing unpacked copy if the files changed in place. Pin PaperProof to the toolbar.
3. Select an ordinary HTTPS webpage and open the toolbar icon. The Chrome side panel shows the current site. Choose **Monitor this site** and approve that specific host in Chrome. Opening PaperProof leaves monitoring disabled until you grant it.
4. Use **Remove site access** to revoke a host and **Monitoring and privacy** to pause all monitoring. The inbox offers search, filtering, review, dismissal, deletion and clearing. The default history limit is 150 entries for 14 days.

For an audited export, copy the extension ID from the side panel or `chrome://extensions`. Start the app from the branch root in PowerShell:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\application\Start-PaperProof.ps1 -ExtensionId '<your-extension-id>'
```

Start without `-ExtensionId` to keep manual PDF and snapshot uploads available with the extension bridge disabled. Use `-Port 8052` or another unused port when running alongside v0.1.0. Enter the same port and the session key printed by startup in **Local app connection**. Use a fresh data directory with `PAPERPROOF_DATA` when testing against existing local job history.

The repository release is v0.2.0. It includes Chrome extension build 0.2.1, the build used for acceptance testing.

## Save and review

- **Review and save a PDF** opens the existing capture review on the current tab. Check the visible snapshot, exclude sections, redact phrases, and choose whether to preserve approved HTTPS links. Approve the snapshot before selecting **Save with PaperProof**. One more click downloads the audited PDF from PaperProof Review.
- The local app creates a Chromium print from the inert snapshot, opens the generated PDF, checks source pairing, and verifies the PDF. The first export uses default print. **Generate and re-audit** optionally runs recovery and produces a separate file with a fresh audit. A successful export can still have uncertainty or possible losses.
- **Save sanitized HTML** still works independently of localhost. Use it with **Audit an existing PDF** in the local app. PaperProof never acquires a native Chrome saved PDF automatically. Select the saved file yourself.
- PaperProof Review leads with section findings, missing source passages, changed values, recovered evidence and uncertainty. Select a passage to inspect its PDF evidence. The app highlights a region only when the verifier supplies valid page coordinates. Full PDF inspection, PDF downloads and integrity reports are secondary controls.

## Known limits

The monitor samples the visible main document and accessible CSS. It can find closed disclosures, possible print hiding, overflow, busy regions, embedded material and sampled overlaps. A signal can have a benign cause, and a clear scan can miss loss. Cross-origin CSS rules, closed shadow DOM, unsampled content, virtualization, protected frames and exact browser print-layout behavior are outside its direct inspection. Automatic monitoring reads only observable structure and a bounded title for sensitive-page screening. It stores site origins, an opaque document key and risk metadata. Complete content and title storage require snapshot approval.

The native print cue uses trusted `beforeprint` and `afterprint` events on approved sites. Browsers can signal preview and cancellation, emit duplicate events, or omit events in some pathways. The extension observes events while monitoring is active. It never opens or changes native print automatically. [Chrome side panel API](https://developer.chrome.com/docs/extensions/reference/api/sidePanel) · [MDN beforeprint](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeprint_event) · [MDN afterprint](https://developer.mozilla.org/en-US/docs/Web/API/Window/afterprint_event)

The extension’s public-site screening uses conservative origin, URL and page cues. It can miss poorly labeled sensitive sites and skip legitimate public pages. Grant monitoring only to approved public document sites. Some hosted pages require identity or permission that PaperProof cannot classify. The audited export prints the sanitized snapshot, whose layout and print styles can differ from the original webpage. The local verifier has no OCR and can abstain on duplicate or poorly extracted text, embedded graphics, complex layout and links without reliable matches. A reviewed, dismissed or confirmed finding is a local user decision recorded separately from the audit. The inbox shows a section as confirmed only after a reviewer records that decision.

Manual snapshot redaction and file storage limits remain in place. Removing an inbox record removes extension metadata. Manage approved source and PDF retention separately in the local application’s data directory. Pairing keys last for a browser session and are invalid when the paired app restarts with a new key. Pair again if you intentionally restart either side. [Privacy details](extension/PRIVACY.md)
