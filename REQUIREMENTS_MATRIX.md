# VeriClaim — initial compliance and delivery checklist

Upstream `main` tree `0209b9e4236378977a51bbbd55dc120bc129a570` was inspected read-only. The local core specifications, schema, synthetic contract, inputs and expected official routes matched their upstream text. Upstream ships expected JSON, not a runnable evaluator. The local runner is a team implementation, not a jury script. Local folder has no Git metadata (`git rev-parse` failed); no branch, remote, status or diff can be inferred.

| Requirement | Official source | Current implementation (initial) | Evidence | Status (initial) | Missing elements | Priority | Proposed improvement |
|---|---|---|---|---|---|---|---|
| Start, ingest, validate auto claims | README, ARCHITECTURE | Shared Python pipeline, CLI examples and web form | `run.py`, `ui.py`, 8 baseline tests | Partially implemented | Directory CLI, stricter inputs and scopes | P0 | Validate amounts, dates, policy, attachment boundaries |
| At least two modalities | README | JSON, text, SVG geometry heuristic | Four visible cases pass | Fully implemented and verified for synthetic inputs | Raster/scan/audio not part of current verified path | P1 | Local optional inference, explicit method labels |
| Structured official store | contracts, ARCHITECTURE | Dicts and limited validator | 11 baseline schema passes | Partially implemented | Unique IDs, provenance, rejection before arbitration | P0 | Validated store and stable source evidence |
| Contract search and applicable citations | README, evaluator guide | Keyword matching, fixed clause identifiers | Official four pass | Incorrectly implemented for renamed/ambiguous terms | Dynamic roles, semantic support | P0 | Retrieve lexical candidates and recognize supported clauses separately |
| Blind arbiter | README, ARCHITECTURE | Pure `arbitrate` over store | Existing blind test | Fully implemented and verified for original arbiter | Validate evidence at boundary | P0 | Preserve pure interface |
| Risk scoring, routing, compensation | Results expectations, contract | Bounded score, precedence, floating-point amount | 11 development pairs pass | Partially implemented | Missing vs zero, quote relevance, exclusion score divergence, exact money | P0 | Separate dimensions, gated findings and decimal arithmetic |
| Unsupported output rejected | README, evaluator guide | ID existence only | Invented ID test | Partially implemented | Correct-ID/wrong-statement checks | P0 | Validate deterministic derivation, reject and abstain |
| Perturbation and metrics | Evaluator guide, results expectations | Local runner and 7 development variations | Baseline 11/11 pair, 8/8 tests | Partially implemented | Error descriptions, independent holdout, improper auto-payment metric | P1 | Preserve baseline and explicitly label all splits |
| Human review and demo | Brief advanced, submission | Basic review UI, arbitrary append | `ui.py`, `ui_page.html` | Partially implemented | Real progress, immutable recommendation and review rationale | P1 | Investigation tabs, session audit and export |
| Data privacy | README, DATASETS, SUBMISSION | Loopback UI, optional external photo API | Read-only audit | Incorrectly implemented for unapproved external evidence transfer | Remove cloud path; enforce safe ingestion | P0 | Local-only analysis |
| Synthetic-only submission / demo | DATASETS, SUBMISSION | Sample and pack supplied; no model data present | Recursive inventory | Fully implemented and verified for supplied inputs | No licensed damage-validation corpus | P1 | Retain demo data and document model limitations |

## Task checklist

- [x] Recursive audit; check upstream specifications and local Git state.
- [x] Run inherited test/evaluation baseline without overwriting inherited results.
- [x] Bounded local ingestion, provenance, relevance, supported policy semantics, deterministic arbiter.
- [x] Implement optional local model adapters; runtime evidence and blockers documented separately.
- [x] Web investigation workflow, progress, human review, and export.
- [x] Official regression, robustness, quantified development ablation and limitations.
- [x] Reproducible launch and jury guide, final readiness assessment.
- [ ] Independently validate damage/undamaged, multilingual fields and speech, and external fraud/decision holdout (blocked on data and benchmark prerequisites).

See the [final compliance matrix](DELIVERY_REPORT.md#initial-versus-final).
