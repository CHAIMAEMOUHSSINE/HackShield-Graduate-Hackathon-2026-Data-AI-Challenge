# Initial project audit

The project was a Windows directory export, not a Git checkout. No source branch or local remote could be verified. `.dist` was empty; the eight Python source/test files used the standard library except for the optional PDF reader and cloud VLM. The supplied Word fiche describes a broader research concept; the upstream README/brief and evaluator files govern the hackathon minimum. No external dataset was downloaded and no source policy, challenge file or expected label was edited.

## Findings

- Input fixtures consist of four public development claims and a standalone sample. Three SVG drawings have explicit labels and synthetic graphics; the inherited heuristic ignores text nodes but uses red geometry and obtains view from the source filename. This is not independent damage perception. No photos, image annotations, audio, weight files or independent fraud labels were present. `data/vehide` was instructions only.
- The inherited arbiter is already a pure function, shared by CLI and web. The official four synthetic claims and standalone sample behaved as expected. Preserve the output contract and existing test intent.
- The inherited estimator always used one ID for any quote, searched the first field match, did not establish relevance before comparisons, and gave lower claimed amounts the same fraud treatment as inflation. Excluded claim 004 scored `0.72` in the store and `0.05` in its decision. Incomplete claims could inherit heuristic photo penalties.
- The output validator checked only citation membership. `done` filtered unknown evidence IDs before validation. Contract IDs were hardcoded; date-less policy data could be accepted outside the intended sample. `0.95` extraction confidence and the fraud base rate were heuristic, not calibrated.
- Paths were allowed anywhere under the project root; XML and uploaded content lacked appropriate bounds. The optional photo path shared base64 evidence with a third party. Reviews accepted arbitrary unauthenticated content without retaining the original recommendation or requiring a reason. The UI marked all stages complete regardless of actual agent status.
- The runner’s fraud confusion counts are review-routing proxies, not confirmed fraud labels. Its percentile used a lower order statistic and there was no independent test split.

## First run (before application changes)

`py -3.12 -m unittest discover -s tests -v`: **8/8 passed**. First CLI rerun to a separate temp directory: **4/4 official**, **7/7 perturbations**, **11/11 store-schema checks**, **0 nonexistent citations**, **2/2 exact automatic routes**, **9/11 review**, **4 invalid-input errors**. Mean 2.2 ms, reported legacy p95 3.0 ms, max 4.4 ms. This ran the synthetic, no-network path and is not a neural benchmark. Legacy `results/` files are retained. This is the reproducible starting point, not independent validation.

See [requirements](REQUIREMENTS_MATRIX.md) for priorities. The verification gates are preservation of all official cases, fail-safe routing for new inputs, verifiable money and reviewer audit, and honest model/benchmark labeling.
