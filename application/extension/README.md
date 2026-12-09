# PaperProof Capture for Windows Chrome

For the Chrome side panel, per-site monitoring, review inbox and paired audited export, see the [v0.2 setup and workflow](../PROACTIVE_REVIEW.md). The manual workflow below remains available without local app pairing.

Save a reviewed HTML snapshot of text, headings, lists, tables and open sections already rendered in your Chrome tab. Import the file into the local PaperProof app to audit a PDF you already made or to generate a separate comparison export.

## Install locally

1. In current Google Chrome on Windows, open `chrome://extensions` from the address bar.
2. Enable **Developer mode**. Select **Load unpacked** and choose the `application/extension` folder containing `manifest.json`.
3. Open Chrome’s puzzle-piece menu and pin **PaperProof Capture** to the toolbar. After changing the extension files, reload the extension from `chrome://extensions`.

Use your normal Chrome profile. If browser or organizational policy blocks unpacked extensions, follow that policy. [Chrome’s installation guide](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world#load-an-unpacked-extension)

## Capture and audit your own itinerary

1. Open the itinerary or results page through ordinary browsing. Capture a page you are allowed to keep. Complete any legitimate sign-in yourself, and open only the sections you want included. Leave the page at the same state through printing and capture.
2. Use **Ctrl+P** and choose **Save as PDF** as the destination. Review Chrome’s preview and save the original PDF you want to audit. Printing might omit some material even though Chrome displays it on the webpage.
3. Return to the webpage and click **PaperProof Capture** in the toolbar. In the review tab, click **Capture this tab**. Examine the preview. If a needed region is missing, go back to the source, open it normally, and begin a new capture.
4. Use **Exclude sections** to remove entire regions. Use **Redact a word or phrase** for passenger names, booking references, or other details. Keep HTTPS link destinations only when you have reviewed them. Check **I reviewed this snapshot and removed sensitive information** and select **Save sanitized HTML**.
5. Open the running PaperProof app and choose **Audit an existing PDF**. Add the HTML you just saved and the corresponding original PDF. Review the displayed source and any source mismatch warnings before reading verification findings.

The original PDF may still contain the information you excluded from the HTML. PaperProof preserves the PDF you supply. Keep the snapshot, PDF and audit files in a location appropriate for their sensitivity.

## What capture supports

- The extension takes one read-only observation of the currently loaded main document region. It retains supported text already inserted by JavaScript, visible text associated with controls such as a checklist label, table headings and simple cells, and the supported contents of sections already expanded. It preserves a closed section’s visible heading only.
- The HTML is reconstructed with safe layout defaults and a small allowlist of computed typography, colors, alignment and page background. It can differ from the original screen and print layouts. URLs are optional. Missing images, fonts, scripts, and omitted regions can limit what PaperProof can verify against the HTML.
- Search and navigation semantics, disclosure state and supported visible control labels are saved as inert information. The export excludes active controls, field values, disclosure target IDs, original event handlers and arbitrary attributes. A visible control label can still carry sensitive text. Review it before approving the snapshot.
- Cross-origin and other nested frames, custom elements and their shadow DOM, canvas, protected media, images, access checks, inaccessible resources and never-rendered virtualized items are outside this version’s capture scope. For partially loaded content, inspect the snapshot before using it as evidence.
- Chrome denies active content access on some pages. This extension also requires HTTPS and refuses recognizable sign-in or access-check pages. It does not complete authentication or CAPTCHA, interact with booking or payment controls, or fetch additional page resources.

## Run the checks

From the project root with the application virtual environment available, point Playwright at its existing bundled Chromium or install bundled Chromium for the test. Use the **full** Chromium build. The tests use local synthetic fixtures and block network requests.

```powershell
& './application/.venv/Scripts/python.exe' -m playwright install chromium
& './application/.venv/Scripts/python.exe' -B application/extension/tests/test_snapshot.py
```

The harness loads the shipping extension unchanged to check permissions and worker registration. It then runs the same code in a temporary copy with access to one mocked HTTPS fixture, because Playwright does not click Chromium’s native toolbar. The check does not rely on bypassing website controls or granting real websites broader permissions. For ordinary use install from Chrome’s Extensions page. [Playwright extension testing](https://playwright.dev/python/docs/chrome-extensions)

Capture from Chrome is an application feature separate from PaperProof’s frozen exploratory evaluation.
