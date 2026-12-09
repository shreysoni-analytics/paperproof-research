# Distribution terms and third-party notices

Release terms approved by Shrey Kalpen Soni — PaperProof Research Project apply to material for which the project holds or has permission to grant the applicable rights.

| Material | License |
|---|---|
| Eligible project software | **AGPL-3.0-only** covers the application, extension, frozen research engine, evaluation and utility scripts, and original test code. [Software license](LICENSE) |
| Eligible research materials | **CC BY 4.0** covers the eligible original fixtures, reports, data, figures, screenshots, documentation and representative PDF evidence. [Research materials license](LICENSE-RESEARCH.md) · [Attribution instructions](ATTRIBUTION.md) |

PyMuPDF/MuPDF is offered under the AGPL or a commercial license. Third-party components, permitted embedded fonts and upstream notices retain their own terms. [PyMuPDF licensing](https://pymupdf.io/licensing)

| Installed or optional dependency | License and usage |
|---|---|
| PyMuPDF 1.26.7 and underlying MuPDF | AGPLv3 or Artifex commercial terms. Uses installed wheels for verification and rasterization. |
| Playwright for Python 1.57.0 | Apache-2.0. Provides browser automation. |
| FastAPI and Pydantic | MIT. HTTP API and validation. |
| Uvicorn and Starlette | BSD-3-Clause. Local ASGI server and framework. |
| React, React DOM and Vite | MIT. Interface and build tool. |
| Lucide React | ISC, with Feather icon attribution. [Lucide notice](licenses/Lucide.txt) |
| TypeScript | Apache-2.0. Build and type checking. |
| Chromium/Google Chrome | Browser distribution carries its own third-party notices. Chrome is supplied by its publisher. The pinned research browser is installed through Playwright.

Python and npm lockfiles identify the remaining direct and transitive packages. The package managers install them from their registries. Upstream licenses and notices accompany those distributions. The proposed repository excludes installed packages, compiled frontend bundles, browser distributions, and dependency caches. Bundling them later would require a separate notice and distribution review.

The released evidence comes from project-authored synthetic fixtures and aggregate analysis. The six third-party webpage snapshot bundles, their PDFs and cropped imagery are excluded. See [source provenance and publisher terms](docs/REPRODUCTION.md#public-webpage-snapshot-provenance) for permissible reproduction paths.

The archived Chromium PDFs contain subset-embedded Windows Arial with editable-embedding flags. These font bytes remain within the PDFs. The vector outcome chart contains subset-embedded DejaVu Sans under the upstream font notice. The repository contains no standalone font binaries. [Microsoft document embedding guidance](https://learn.microsoft.com/en-us/typography/fonts/font-faq) · [DejaVu font notice](licenses/DejaVu.txt)
