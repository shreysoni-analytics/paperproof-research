# PaperProof Phase 3A blind evaluation procedure

One collection, four arms, one sealed prediction run. The engine is the accepted Phase 2B implementation. The Phase 2 research protocol remains the source of the research questions, accepted metrics and prospective thresholds. The study uses inferred policy in the executable run. Independent export-policy judgments go into custodial annotations and do not enter the runner.

## Separate roles, accounts and directories

| Role | Receives | Retains privately |
|---|---|---|
| Source custodian | Neutral reviewer package, sampling frame and permitted captures | Sampling seed and record, source provenance, user export context, pre-run source annotations |
| Export operator | Frozen execution package and read-only source-only collection on a dedicated account or VM | Frozen output tree and prediction receipt until transfer |
| Reviewers | Neutral reviewer package, neutral source materials and arm-masked PDF packet | Independent judgments and adjudication notes |
| Evaluation custodian | Independent evaluator package, frozen run and receipt, private arm mapping and final masked review | Original and translated annotations, commitment hashes and final report |

Provision a clean Windows VM or equivalent isolated Windows account matching the frozen runtime before loading inputs. Keep execution code, source-only inputs and writable outputs in separate non-nested directories. Mount only the execution package and copied source-only inputs, plus the pinned dependency and browser cache needed by the process. Keep custody, review and evaluator directories physically inaccessible to the execution account. Do not use a shared mount, Git checkout with private files, shared temporary directory, or linked directory for annotations. The runner rejects undeclared input files and annotation-shaped manifest extensions. This complements separated permissions and is not an operating-system sandbox for arbitrary users or processes.

## 1. Freeze the collection before execution

The independent custodian follows the neutral sampling requirements and commits the final ordered case list, snapshot hashes and reserve/attrition log. Resolve sampling shortfalls using the precommitted reserve order before doing the one-shot experimental run. If a baseline-only screening pass is needed for sampling, keep it in custody, apply the predeclared sampling rules, and do not share its judgments or use its results to alter the frozen package. Document screening and any enrichment in the analysis record.

Use a source directory with `collection.json` and only its declared files under `assets/`. The UTF-8 collection manifest has schema `paperproof.source-collection.v1` and a nonempty `cases` list. Each case has a stable lower-case ASCII `id`, a `kind` of `synthetic` or `public_snapshot`, an absolute entry `url`, and a `resources` list. Each resource has `url`, relative `path`, `mime` and lowercase `sha256`. Every case must include its entry HTML at the entry URL. Map absolute original URLs to their captured payloads. Reusable assets can be referenced from multiple cases. The input schema and runtime allowlist are in the execution package.

HTML, CSS and the listed inert image and font types can be replayed. Public scripts, uncaptured resources and live network requests remain outside the frozen replay. Synthetic inline scripts run under the existing replay constraints. Record unsupported capture behavior and missing dependencies separately with the custodian. The source receipt preserves exact input hashes without mounting provenance files that contain reviewer labels. Material exceeding the accepted inventory or rendering capabilities remains reportable.

## 2. Verify the runtime and run all arms

Install the exact CPython and dependency versions in the execution package's `RUNTIME.json` and `requirements.lock`. Run `python -m pip install -r requirements.lock`, then set the absolute `PLAYWRIGHT_BROWSERS_PATH` and run `python -m playwright install chromium` before limiting network access. The runner checks the pinned platform, package payloads, browser payloads, launched Chromium version, and four baseline fonts. Use the reference Windows build and preserve its fonts and rendering settings. The runtime receipt specifies files checked. Additional platform fonts may still affect non-Latin fallback, and should be controlled by the VM image.

In the export environment, use absolute paths. `$engineDigest` is independently obtained from the Phase 3A release, rather than inferred from the execution folder supplied by an unknown party.

~~~powershell
$env:PLAYWRIGHT_BROWSERS_PATH = 'C:\PaperProofRuntime\browsers'
& $py -I -B "$engine\blind_run.py" --verify-engine
& $py -I -B "$engine\blind_run.py" --expected-engine-digest $engineDigest --sources $sources --out $run
~~~

Compare the first command's digest with the independently recorded expected value. The output directory must be new. A runner exit code of 2 means the full planned matrix was recorded with one or more technical failures. Preserve and seal that output. A run with `RUN.json` still marked `running` is incomplete and cannot be sealed. Retain the failed attempt and report it. Do not selectively rerun individual pages or arms; after any label exposure the runtime and engine remain closed to adjustments.

The runner writes `RUN.json`, `input-receipt.json`, `predictions.json`, per-page source inventories, recovery decisions, interventions, policy evidence, PDF artifacts, and 96 DPI page renders. Candidate PDFs are retained where produced. Technical errors are retained by case and arm, including when adaptive execution is blocked by a failed baseline. Verifier and rendering failures are recorded separately from availability of the PDF. Timing, output bytes and page counts are recorded where available. Stable unit IDs derive from the case ID and DOM locator. Unsupported cases and uncertain units remain in the predictions.

## 3. Seal before releasing any annotation

~~~powershell
$predictionDigest = & $py -I -B "$engine\seal_predictions.py" $run
& $py -I -B "$engine\seal_predictions.py" $run --verify $predictionDigest
~~~

Send the printed receipt to the evaluation custodian through an independent channel and write-protect the output tree. Save the engine manifest SHA-256, input receipt SHA-256 and prediction receipt outside the run. The seal covers every artifact byte and relative pathname in the run, including input receipt, metadata, predictions, inventories, candidate and primary PDFs, PNG renders and logs. It binds the external engine manifest by hash. It uses sorted names, per-file SHA-256 and compact canonical UTF-8 JSON with a final LF, excluding the seal file itself. Identical artifact bytes give identical receipts. A new browser run can have different PDF metadata or timings and constitutes a different experiment. Do not add files to the sealed directory.

## 4. Issue arm-masked reviews

In the evaluator environment, mount the sealed run read-only. Verify the expected receipt before repackaging. Keep the reviewer packet and private mapping in separate directories. Record the printed mapping digest and independently retain the packet receipt. The review packet contains one named slot per planned arm, with a null file for an unavailable PDF.

~~~powershell
$mappingDigest = & $py -I -B "$eval\custody.py" issue --run $run --expected-digest $predictionDigest --expected-engine-digest $engineDigest --packet $packet --private $private
~~~

Give reviewers the neutral handoff ZIP, neutral source copy and PDF packet only. Withhold predictions, render filenames, candidate logs, mappings, operator details and development results. PDF contents can reveal whether two exports are identical, so ask reviewers to judge individual units and never guess arm labels. Obtain two independent unit reviews and freeze them before privately identifying the default PDF or unavailable default slot for comparative layout. Keep the remaining arms masked. Adjudicate disagreements and freeze the final masked annotation bytes. Record missing cases, units with unresolved identity and layout uncertainty. Keep agreement and adjudication records separately under custody. Never release annotations to the export operator.

## 5. Evaluate the sealed run in custody

~~~powershell
$reviewDigest = (Get-FileHash -Algorithm SHA256 -LiteralPath "$private\adjudicated.json").Hash.ToLowerInvariant()
& $py -I -B "$eval\custody.py" translate --review "$private\adjudicated.json" --mapping "$private\ARM_MAPPING.json" --review-sha256 $reviewDigest --mapping-sha256 $mappingDigest --out "$private\translated.json"
& $py -I -B "$eval\evaluate_blind.py" --run $run --expected-digest $predictionDigest --expected-engine-digest $engineDigest --labels "$private\translated.json" --out "$private\evaluation.json"
~~~

The evaluator verifies the sealed artifact tree before reading annotations, validates the bindings to both receipts, and reports each planned arm. A missing or failed export becomes uncertain and stays in any known denominator. A failed baseline cannot invent a recovery denominator. Gold units missing from inventory are retained and flagged as lacking a prediction. A reviewer can judge an existing PDF even when the automated verifier abstains or fails. A denominator of zero is N/A. Unknown excluded-unit outcomes enter the conservative upper bound. A missing review or unknown critical layout decision prevents claiming a complete pass. Report counts, paired page-level estimates where meaningful, descriptive Wilson intervals and all workflow failures. Publish only as separately authorized, with the original gates applied exactly as written.

## 6. Preserve the one-shot record

Archive both committed receipts, the sealed run, source collection and sampling ledger, arm-masked packet, independent judgments, gold hashes, translation and evaluator output. Keep restricted review files in custody. Compare adaptive with the strongest eligible fixed arm on shared cases. Disclose failures or disagreement in the report. Treat implementation changes after release as a different experiment and use a new independent holdout for any later validation.
