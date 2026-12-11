# VeriClaim SQUAD_JWT — installation et exécution

Ce prototype traite **des dossiers d’assurance automobile synthétiques uniquement**. Le dossier officiel, le schéma, les étiquettes et le contrat fournis ne sont pas modifiés. Aucun service payant ni clé ne sont requis.

## Windows (PowerShell, CPython 3.12)

```powershell
Set-Location -LiteralPath 'C:\Users\Chaimae\Downloads\vericlaim-solution (3)'
py -3.12 -m unittest discover -s tests -v
py -3.12 run.py
py -3.12 ablate.py
py -3.12 run.py --claim-dir data/sample-claim
py -3.12 ui.py
```

Open <http://127.0.0.1:8000>. The CLI and web use `vericlaim.pipeline.run`. `run.py` writes `results/verified/`; previous `results/` files are retained as historical artifacts. Use `--out` to archive each repeat run separately. The evaluation labels are not consumed during analysis. For a new directory, use `claim.json` and relative attachment paths confined to the directory. External quotes can use `claim_id`, `date` (`YYYY-MM-DD`) and `amount_eur` (decimal EUR TTC) in one JSON object or one CSV row. Equivalent labelled text fields are supported. Scans must have attachment `type:"document"` (web checkbox); otherwise supported rasters are sent to visual analysis. Arbitrary user dossiers remain for human review; they cannot obtain the kit-only SVG evidence qualification.

### Démonstrations locales conservées

Le tableau de bord liste aussi les exécutions en lecture seule de `.demo-local/`, conservées entre les redémarrages. Avec l’interpréteur et les modèles facultatifs configurés ci-dessous, `python prepare_demo.py --photos "$HOME\Downloads\archive (1)"` lance les dix scénarios et reprend les dossiers incomplets sans remplacer les résultats sauvegardés. Il copie seulement quatre JPEG de validation à titre illustratif et génère les PDF et les WAV de test. Les photos ne sont pas des preuves liées aux sinistres fictifs. Le répertoire reste local et est ignoré par Git.

Sans l’archive ni packages supplémentaires, lancer `py -3.12 -S prepare_demo.py` pour enregistrer six dossiers synthétiques. Pour produire les rapports PDF optionnels des photos de validation, suivre [la provenance et les commandes médias](MEDIA_PROVENANCE.md).

Ouvrir `http://127.0.0.1:8000/?dossier=demo-01` pour voir le score du cas suspect ; l’onglet **Cohérence & risque** détaille les règles. Le tableau de bord distingue un score calculé de **0 / 100**, **Non évalué** et **Non applicable**. La présentation est disponible à `/jury`. Pour une deuxième instance en parallèle, lancer `py -3.12 ui.py --port 8001` et remplacer `8000` par `8001` dans l’adresse.

## Optional real inference

Install dependencies in a virtual environment, not the base demo interpreter. Review the [Ultralytics licensing terms](https://www.ultralytics.com/license) before redistribution or deployment. Install only from trusted sources; weights may contain executable Python serialization. Do not upload checkpoint files to the app.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-models.txt
New-Item -ItemType Directory -Force models-local\ocr | Out-Null
$env:VC_OCR_HOME = (Resolve-Path models-local\ocr).Path
$env:VC_OCR_LANG = 'fr,en'
.\.venv\Scripts\python.exe -c "import os,easyocr; easyocr.Reader(['fr','en'],gpu=False,model_storage_directory=os.environ['VC_OCR_HOME'])"
curl.exe --fail --location --output models-local\yolov8n.pt 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt'
$env:VC_YOLO_WEIGHTS = (Resolve-Path models-local\yolov8n.pt).Path
$env:VC_YOLO_MODE = 'coco'
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-tiny',revision='d90ca5fe260221311c53c58e660288d3deb8d356',local_dir='models-local/whisper-tiny')"
$env:VC_WHISPER_PATH = (Resolve-Path models-local\whisper-tiny).Path
.\.venv\Scripts\python.exe ui.py
```

Network is used only to provision dependencies/model artifacts above. At analysis time the adapters use local weights; there is no cloud inference connector. EasyOCR Arabic requires provisioning the separate `ar,en` reader and setting `VC_OCR_LANG=ar,en`. The default device is CPU (Faster-Whisper INT8). `VC_TORCH_DEVICE=cuda` and `VC_WHISPER_DEVICE=cuda` require independently compatible GPU wheels/drivers; this delivery did not validate GPU operation. `VC_MODEL_TIMEOUT_SECONDS` defaults to 90 per worker. Model processes are cold per attachment; there is no misleading warm-cache claim. Set no model variables to run the synthetic demonstration offline.

Verified detection is **YOLOv8 COCO vehicle-object detection only**, not trained damage detection. A trusted local custom checkpoint explicitly configured in `damage` mode must pass the class allowlist; that is an adapter, not a validated model. Original SVG illustrations are never forwarded to YOLO. The `.pt` hash, exact model version and supported limitations are reported when inference runs. See [delivery report](DELIVERY_REPORT.md) for actually executed model checks.

## Architecture and boundary

```text
CLI or loopback web
  └─ Intake → form / trusted policy registry / parallel attachment agents
       └─ source hashes + provenance + claim/incident linkage + store validation
            ├─ deterministic consistency, score and quote selection
            └─ blind arbiter → canonical output validation → letter and JSON
                 └─ web review history (append-only in session, separately exported)
```

Official EvidenceStore fields remain; `schema_version`, `findings`, `completeness`, `integrity` and per-stage telemetry extend the envelope. `source_ref`, hash (for attachments), method, validation state, relevance and `owner_claim_id` identify each record. Document candidates carry original text, normalized value, page and available OCR polygon/confidence. Audio segment records carry timestamps, text and model indicators. An ID is stable for the same manifest; attachment IDs are positional and not global identifiers. Repeated contradictory values are retained. Duplicate matches (exact SHA-256 or within-claim raster dHash distance ≤5) are investigative observations only. dHash precision is not established; web cross-claim exact matching covers this session only.

The risk index uses `1 − ∏(1 − contribution)` with no base rate: linked quote predating incident (0.50) and declared repair estimate exceeding the linked quote by more than 20% (0.40). Weights and threshold 0.50 are transparent prototype rules, not estimated probabilities. At most one contribution per rule for one selected quote. The alternate additive variant is offline only. Documents with conflicting critical fields or quotes with distinct dates/amounts are not automatically reconciled. Missing evidence, OCR candidates (even a high confidence score), speech content and raster observations do not drive payment or scoring in this release. The numeric `0` required by the official store is a placeholder when `assessment` is `insufficient` or `not_applicable`; the UI displays *Non évalué*. Official excluded case 004 retains the expected legacy risk label `low` without claiming the exclusion proves low actual fraud risk.

BM25 retrieval scores are informative. The contract is applied only if its roles match the reviewed kit clause wording; clause IDs can be renamed. The supported policy header and section format is intentionally narrow. A missing, unfamiliar or conflicting required clause blocks automatic action. For the official sample only, the legacy standalone policy has no effective dates; its assumption is visible in the explanation. Payment uses `Decimal` and subtracts the stated deductible; the declared repair estimate is a separately labelled prototype cap, not a claimed clause or universal insurance formula.

Only specialists see files. The arbiter consumes a validated structured store and recomputes findings. No generative LLM writes or decides critical outcomes. The output validator checks ownership and exact equality with the canonical evidence-derived recommendation, including citations, wording and calculation. This catches post-derivation changes; it is not an independent formal proof that rules or parsers are correct. A failed check yields abstention, not a rewritten amount.

## Loopback API

| Endpoint | Contract |
|---|---|
| `GET /cases` | Names of the official and development fixtures |
| `GET /session` | Random process-scoped token for local requests; never persist or export it |
| `POST /analyse` | `{ "case": "CLM-SYN-001" }` or `{ "claim": {...}, "files": [{"name":"quote.png","type":"document","data":"<base64>"}] }`; HTTP 202 with `id` |
| `GET /jobs`, `GET /jobs/{id}` | Bounded session list or a job with per-stage statuses, canonical `result.d`, structured `result.store` and distinct `reviews`. Terminal failure never includes a fabricated result. |
| `POST /review` | `{ "id":"…", "action":"request_evidence", "note":"…" }`; HTTP 201 and immutable event snapshot; does not move money or rewrite analysis |
| `GET /metrics` | Development benchmark artifact, separate from local activity |

POST requires `Content-Type: application/json` and returned token in `X-VeriClaim-Session`. Over-limit queue capacity returns 429. `results/verified/example-decision.json` is the official-compatible wire decision, not the job wrapper. `fraud_assessment` and `completeness` disambiguate the numeric fraud field and existing route categories; `compensation.final` is authoritative decimal text when present.

## Security and retention

Loopback host and request token only; no multi-user identity or production authentication. The UI uses DOM text nodes, a restrictive CSP, bounded request/attachment limits and decoder signatures. Specialist PDF/raster/audio decoding runs in deadline-bound child processes; these are **not OS security sandboxes**. Only repository SVGs are accepted. Uploads live in temporary directories while running and are removed on normal completion. Session history (24 recent jobs) and reviews are in memory only; export explicitly, and keep exported evidence private. Preview blobs are browser-local. A local analyst marker is not a verified investigator identity. Do not expose this server over a tunnel, proxy or public network. Use only synthetic, permitted data.
