# Démonstration VeriClaim — cinq minutes, sans audio

Before the demo: run `py -3.12 -m unittest discover -s tests -v`, `py -3.12 run.py` and `py -3.12 ablate.py`. Launch `py -3.12 ui.py`, then open `http://127.0.0.1:8000`. Leave the neural adapters optional; the four official cases do not need models, internet or credentials. The [evaluation report](results/submission/evaluation.json) is available separately from the dashboard.

La [vidéo de démonstration](docs/DEMO_VERICLAIM.mp4) est la capture de l’équipe (4 min 53 s). Elle documente la navigation réelle dans le prototype, sans piste audio. Certains passages sont masqués dans la version publique. Elle se lit aussi depuis
`http://127.0.0.1:8000/demo`. Pour la version interactive, exécuter `py -3.12 -S prepare_demo.py`
et ouvrir `http://127.0.0.1:8000/jury`. Les six dossiers créés sont synthétiques et ne demandent
aucun modèle ni audio. Si le port est occupé, passer `--port 8001` à `ui.py` et adapter les liens.

| Temps | Étape | Résultat vérifiable |
|---|---|---|
| 0:00–0:30 | Objectif | Distinguer couverture, complétude et risque. |
| 0:30–1:15 | Tableau de bord et EvidenceStore | L’arbitre lit les preuves structurées, jamais les pièces brutes. |
| 1:15–2:10 | `CLM-SYN-001` → Compensation | 1 850 € de devis, 300 € de franchise, 1 550 € proposés. Voir `C-05`. |
| 2:10–3:15 | `CLM-SYN-003` → Cohérence & risque | Deux écarts, score 70/100, revue fraude. Aucun paiement ni accusation. |
| 3:15–4:10 | `CLM-SYN-002` et `CLM-SYN-004` | Preuves manquantes → revue humaine ; panne exclue → pas de couverture. |
| 4:10–5:00 | Mesures et limites | 4/4 cas officiels et 7/7 perturbations ; aucun résultat généralisé à la fraude réelle. |

Run the specific test on stage:

```powershell
py -3.12 -m unittest discover -s tests -p test_integrity.py -k instruction_text -v
```

Optional multimodal smoke, with variables from [SOLUTION.md](SOLUTION.md) and licensed/synthetic inputs:

```powershell
.\.venv\Scripts\python.exe model_smoke.py --ocr --photo C:\path\bus.jpg --speech C:\path\synthetic.wav --out results\verified\multimodal-smoke.json
```

Use the [Ultralytics example image](https://raw.githubusercontent.com/ultralytics/ultralytics/v8.3.0/ultralytics/assets/bus.jpg) as a COCO smoke input only. Use a local synthetic voice fixture (e.g. SAPI reading an English incident statement), not a claimant recording. The optional smoke is not evidence of model accuracy, fraud performance, or the ability to detect damage. The safest live run shows the four official routes without requiring downloads.

To reproduce the checked English voice sample in PowerShell:

```powershell
$voice = New-Object -ComObject SAPI.SpVoice
$stream = New-Object -ComObject SAPI.SpFileStream
$wave = Join-Path $env:TEMP 'vericlaim-synthetic-voice.wav'
$reference = 'The incident happened while parking. I reported damage to the left side of the vehicle.'
$stream.Open($wave, 3)
$voice.AudioOutputStream = $stream
$voice.Speak($reference) | Out-Null
$stream.Close()
.\.venv\Scripts\python.exe model_smoke.py --speech $wave --speech-reference $reference --out results\verified\speech-reproduction.json
```

## Likely jury questions

- **Why not a fraud probability or an ML classifier?** The labels are synthetic route expectations, not adjudicated fraud. Transparent rules are verifiable now; a statistical model needs a frozen, representative labeled holdout and evidence of incremental value.
- **What exactly does the blind arbiter see?** The validated structured store. No raw paths opened, no file or network reads, no LLM generation.
- **Does a citation guarantee support?** No. Roles must match supported clause wording and the published facts/calculation must match the evidence-derived canonical output. The tests cover valid citation IDs paired with false claims and false amounts. Rule correctness still requires independent review.
- **What is the false-positive rate on undamaged cars?** Unmeasured. The verified COCO model detects vehicle objects, not damage. Neither lack of detection nor a repeated hash is proof of anything about intent.
- **Why can’t a scan alone authorize payment?** A confidence score is not a field verification. Scans, photos and transcripts are useful for investigation but have not been validated for payment-grade use.
- **Will a command in a transcript change the score?** No. Speech and OCR are untrusted observations and never execute instructions. No LLM consumes them for a decision.
- **Can this process real claimant data?** No. Loopback synthetic prototype, no identity provider, no durable case/audit store and no OS-level decoder sandbox.

## Repeatable browser check

In one terminal: `py -3.12 ui.py --port 8765`. In another, start a disposable Chrome, then use Node 22+ to run the check:

```powershell
& "$env:ProgramFiles\Google\Chrome\Application\chrome.exe" --headless=new --remote-debugging-port=9224 "--user-data-dir=$env:TEMP\vericlaim-chrome-qa" --window-size=1360,1000 http://127.0.0.1:8765
node tests/browser_smoke.mjs "$env:TEMP\vericlaim-dashboard.png" "$env:TEMP\vericlaim-workspace.png"
```

Close the disposable Chrome and stop the web server when finished.
