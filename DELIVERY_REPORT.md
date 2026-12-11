# VeriClaim SQUAD_JWT — delivery and evaluation

**Outcome:** reproducible local synthetic competition prototype, with a real evidence chain and an operator workspace. It is not a validated production fraud detector. The highest priority for the team is independent validation and licensed damage-model evaluation, not enabling more models by default.

## Initial versus final

See [initial audit](AUDIT_REPORT.md), [traceability matrix](REQUIREMENTS_MATRIX.md) and [verified competitor review](COMPETITIVE_ANALYSIS.md). The official README, brief, evaluator guide, architecture, policy and schema were verified against the upstream tree; a local team README link was added later, preserving its official body. The public fork’s team reference is documented separately. The working folder is not a checkout; no Git initialization, branch change, commit or push was performed.

| Requirement | Final status | Evidence or blocker |
|---|---|---|
| Official synthetic flows and compatible output | Implemented and verified | 4 official cases, original schema and minimum decision fields, 7 team perturbations, standalone folder CLI. |
| CLI and web share decision path | Implemented and verified | `vericlaim.pipeline.run`, HTTP and Chrome checks. |
| Central structured evidence, relevance and duplicate observations | Implemented and verified on regression inputs | Owner, source hash, method, field provenance, selection, conflict preservation and exact duplicate checks. dHash threshold not scientifically evaluated. No persistent historical database. |
| Coverage, completeness, risk, blind arbitration and calculation | Implemented and verified for the supported synthetic product | Tested remapped clause IDs, missing/unrecognized terms, decimal cents, irrelevant linked evidence, exclusion and abstention. New contract families do not inherit decisions. |
| Grounding and injection safeguards | Implemented and verified on tested paths | Deterministic evidence-derived text and arithmetic, false citation/value/ownership tests, benign embedded commands ignored. Not a proof of future correctness. |
| Local document inference | Native PDF, structured paths and real EasyOCR smoke verified | Direct JSON, CSV, text extraction; native PDF then optional EasyOCR. OCR fields remain uncertain even with high model confidence. No multilingual field benchmark. |
| Local raster inference | COCO implemented and verified; damage evaluation blocked | YOLOv8n COCO returned one `bus` from the public sample. No licensed annotated damage/negative holdout or vetted checkpoint provided. Custom damage mode is not evaluated. |
| Local audio inference | Implemented and verified on synthetic English WAV | Faster-Whisper CPU INT8, local waveform and timestamped segments; no influence on score. Darija, code-switching, other formats and representative speech accuracy not verified. |
| Investigation UI and human override | Implemented and verified for core workflow | Real progress, citations, model/measurement distinctions, JSON export, reason-required review history. Single local operator only; history is not durable. |
| Independent holdout, hybrid ML, model/field metrics | Blocked / not implemented | Public kit and team-authored perturbations cannot test generalization. No real adjudication labels, validated multilingual corpus or annotated damage/undamaged split. |
| Hardened deployment | Not applicable to local demo; production work blocked | No real PII, cloud inference, hosted authentication or durable retention. No Docker/GPU certification. |

## Executed evaluations

- The final regression run was **23/23 passing**, with third-party packages disabled using `py -3.12 -S -m unittest discover -s tests -q`. A regression explicitly replays the arbiter after removal of the original document. A separate isolated rerun retained 11/11 routes after the core edits.
- [Metrics JSON](results/verified/metrics.json), [case report](results/verified/report.html) and [canonical example](results/verified/example-decision.json): **4/4 official**, **7/7 development perturbations**, **11/11 schema checks**, **0 invalid citations**, **0 incorrect automatic payment recommendations out of 1** (the €1,550 recommendation was checked), **2 exact automatic routes** including one exclusion, **9/11 review**. The fraud-review routing proxy is 2 true positives, 0 false positives, 0 false negatives against *synthetic route labels*, not confirmed fraud. The Python runner records host and current latencies. First updated run: mean 6.9 ms, p50 6.4 ms, p95 13.4 ms. Windows 11, CPython 3.12, Core i7-10510U, no neural inference. No API charges; electricity/operator and storage costs not quantified. The first baseline is retained in [AUDIT_REPORT.md](AUDIT_REPORT.md); p95 estimators differ so do not interpret percentiles as a before/after speed test.
- The local Chrome test verified the dashboard, launch, suspicious score, progress, review, job list and risk filter. Desktop renders inspected. No browser authentication or production browser matrix claimed.
- A synthetic [native PDF smoke](results/verified/native-pdf-smoke.json) verified native extraction of the anchored quote, €1,850.00 and `2026-11-18`, all on page 1. A separate Draft 2020-12 validator verified the 11 result stores against the untouched official JSON schema.
- [EasyOCR smoke](results/verified/easyocr-smoke.json) used EasyOCR 1.7.2, CRAFT and the Latin recognizer (`fr,en`, CPU). The generated raster returned the claim ID, date `2026-11-18`, and amount `1850 EUR`, with actual bounding boxes and per-line OCR scores. Cold end-to-end was 13.57 s. The agent marked OCR fields uncertain, and no amount was authorized. One generated example does not establish OCR field accuracy, CER, or Arabic performance. SHA-256: CRAFT `4a5efbfb48b4081100544e75e1e2b57f8de3d84f213004b14b85fd4b3748db17`; Latin `aaa95be1c4a9cb3496879bed7c520886ce1164f89e026f0c54488394e74e8c55`.
- The [image-only PDF smoke](results/verified/scanned-pdf-smoke.json) exercised page rasterization via `pypdfium2` and real EasyOCR fallback, with cold end-to-end 15.23 s. This is the same synthetic layout in a different container, not an independent OCR test.
- [YOLO smoke](results/verified/yolo-smoke.json) used Ultralytics 8.3.0 and official `yolov8n.pt` SHA-256 `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36`. One `bus` detection, detector score `0.87345`, cold end-to-end 8.12 s. Separate direct cold worker run took 14.64 s. Neither run measures damage accuracy, a negative false-positive rate, throughput, or warm latency.
- [Combined document/vision smoke](results/verified/ocr-vision-smoke.json) ran both real specialists against one analysis. Document stage 10.85 s, vision stage 7.20 s, end-to-end 10.85 s. The result remained in human review. This synthetic smoke deliberately pairs unrelated inputs to show wiring; it is not an end-to-end accident claim or evidence of cross-modal accuracy.
- [Verified Faster-Whisper smoke](results/verified/whisper-smoke-verified.json) used Faster-Whisper 1.2.1, `Systran/faster-whisper-tiny`, CPU INT8, checkpoint SHA-256 `dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1`. Two timestamped segments on one generated English SAPI WAV matched 15 reference words with 0 edits after case/punctuation normalization. Cold end-to-end: 4.98 s; this does not estimate expected WER on claimant speech or other languages.
- [Three-modality integration smoke](results/verified/tri-modal-smoke.json) ran all three local model workers in parallel. Document stage 22.40 s, image stage 15.26 s, audio stage 5.48 s, total 22.41 s. OCR and audio remained uncertain by design. This is a single cold integration smoke, not a throughput or quality benchmark.
- **Preserved failures:** Early checkpoints were slow or timed out. The first OCR smoke failed because the system font was missing; the bundled Pillow font resolved it. For audio, an older PyAV source build lacked MSVC and the first binary transfer timed out. Completed wheels initially failed because CTranslate2 required `pkg_resources`; after pinning setuptools, Faster-Whisper’s old PyAV keyword still failed. The [first run](results/verified/whisper-smoke.json) and [first retry](results/verified/whisper-smoke-retry.json) are retained; explicit bounded local PyAV decoding resolved the latter API break. The browser skill launcher file was absent; the fallback drove disposable Chrome using local DevTools, with a bounded readiness fix after an immediate restart failed.

### Paired ablation

[Per-case ablation output](results/verified/ablation.json): bounded rules, additive rules, and bounded without the relevance gate each produced **11/11 exact pairs, 0 improper automatic payments, 9 reviews** on the same development corpus. The suspicious case score was `0.70` bounded vs `0.90` additive. Relevance-off spuriously scored excluded case `004` at `0.70` rather than the default `not_applicable` (numeric schema placeholder `0`), although the explicit exclusion route still prevailed. The regression suite independently exercises a wrong-claim quote alongside a valid one. No route advantage was demonstrated for aggregation choice. Audio/visual scoring, hybrid retrieval/ML and no-validator live experiments were not enabled; unsupported modalities and outputs were tested as conservative regressions instead.

## Jury readiness (internal estimate, not a judge score)

| Official criterion | Weight | Evidence and gap |
|---|---:|---|
| Functional prototype | 25 | Complete synthetic demo, reproducible CLI and web, error paths. No production policy/onboarding. |
| Multimodality | 20 | Multiple genuine intake paths with provenance; strongest verified cross-check is form + quote, not validated neural cross-modal reasoning. |
| Fraud and decision | 15 | Explicit rules, money, human gate, preserved overrides; no confirmed-fraud labels. |
| Evaluation | 15 | Preserved baseline, paired ablation and tests with measured latency; independent holdout and model metrics absent. |
| Traceability | 10 | Blind boundary, actual clauses, ownership and canonical validation; rule correctness is not independently audited. |
| Code and documentation | 10 | Runnable synthetic path with no dependencies; optional dependency tree is not fully locked across CPU/GPU. |
| Presentation | 5 | Six-minute script and rehearsed browser path; no actual jury score. |

**Assessment: ready to rehearse and demonstrate the official synthetic workflow; not ready to claim an advanced validated damage/fraud platform.** Do not claim superiority over competitor reports.

## Changed files and next actions

- Application: `vericlaim/{agents,arbiter,pipeline,schema,policy,intake,models,model_worker}.py`, `run.py`, `ablate.py`, `model_smoke.py`, `evaluate_holdout.py`, `ui.py`, `ui_page.html`, `ui_app.css`, `ui_app.js`.
- Verification: inherited `tests/test_vericlaim.py` retained; `tests/test_integrity.py`, `tests/test_web.py`, `tests/browser_smoke.mjs` added; new artifacts in `results/verified/`.
- Delivery: `.gitignore`, `requirements-models.txt`, `README.md`, `SOLUTION.md`, `RENDU.md`, `AUDIT_REPORT.md`, `REQUIREMENTS_MATRIX.md`, `COMPETITIVE_ANALYSIS.md`, `JURY_DEMO.md`, `DELIVERY_REPORT.md`.
- Next: obtain an authorized reviewed holdout and licensed damage checkpoint with undamaged and hard-negative photos; freeze document/audio splits with human references (including Darija); add independent clause application and false-payment audits. Measure field accuracy, WER/CER, damage mAP/negatives, per-agent failure and latency distributions before changing thresholds or using model evidence for decisions. Compare optional components only under comparable conditions.
- For the future holdout, `py -3.12 evaluate_holdout.py C:\path\manifest.json C:\path\first-run.json` expects a manifest array of objects with `directory` (sibling directory containing `claim.json`), `decision`, `route`, and `eligible_amount_eur` (exact expected EUR, or null). A one-case tooling smoke verified evaluation and overwrite refusal; this was not an independent holdout. Freeze the manifest, attachments and code before evaluation; the tool does not itself make a set independent.

See [SOLUTION.md](SOLUTION.md) for exact installation/launch and [JURY_DEMO.md](JURY_DEMO.md) for demonstration and reproduction steps.
