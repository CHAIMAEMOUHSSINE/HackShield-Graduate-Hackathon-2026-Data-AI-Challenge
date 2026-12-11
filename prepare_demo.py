"""Build ten real pipeline runs for local UI consultation; nothing is uploaded."""
import argparse
import copy
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from demo_archive import ROOT
from run import scenarios
from vericlaim.pipeline import letter, run

OFFICIAL = {name: claim for _, name, claim, _ in scenarios()}


def core_scenarios():
    yield 1, "Deux incohérences · revue fraude", OFFICIAL["CLM-SYN-003"]
    yield 2, "Collision couverte · paiement calculé", OFFICIAL["CLM-SYN-001"]
    yield 3, "Devis absent · revue humaine", OFFICIAL["CLM-SYN-002"]
    yield 4, "Panne mécanique · exclusion", OFFICIAL["CLM-SYN-004"]
    early = copy.deepcopy(OFFICIAL["CLM-SYN-001"])
    early.update(claim_id="DEMO-DATE-05")
    early["incident"]["date"] = "2026-11-20"
    yield 5, "Devis antérieur · une règle de date", early
    yield 6, "Montant déclaré trop élevé · une règle financière", {
        **OFFICIAL["montant x5"], "claim_id": "DEMO-MONTANT-06"}


def write_pdf(path, lines, scan=False):
    if scan:
        from PIL import Image, ImageDraw, ImageFont
        canvas = Image.new("RGB", (1300, 780), "white")
        content = ImageDraw.Draw(canvas)
        content.text((64, 68), "DEVIS DE REPARATION", fill="black", font=ImageFont.load_default(size=55))
        content.multiline_text((64, 200), "\n".join(lines), fill="black", font=ImageFont.load_default(size=34), spacing=25)
        canvas.save(path, "PDF")
        return
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    n = NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject({n("/Type"): n("/Font"), n("/Subtype"): n("/Type1"), n("/BaseFont"): n("/Helvetica")})
    page[n("/Resources")] = DictionaryObject({n("/Font"): DictionaryObject({n("/F1"): writer._add_object(font)})})
    commands = ["BT /F1 18 Tf 53 770 Td (DEVIS DE REPARATION) Tj /F1 13 Tf 0 -44 Td"]
    for line in lines:
        commands += [f"({line}) Tj 0 -28 Td"]
    stream = DecodedStreamObject()
    stream.set_data((" ".join(commands) + " ET").encode("ascii"))
    page[n("/Contents")] = writer._add_object(stream)
    writer.write(path)


def speak(path, text):
    env = {**os.environ, "VC_SAMPLE_WAV": str(path), "VC_SAMPLE_SCRIPT": text}
    command = """
    $ErrorActionPreference = 'Stop'
    $voice = New-Object -ComObject SAPI.SpVoice
    $file = New-Object -ComObject SAPI.SpFileStream
    $file.Open($env:VC_SAMPLE_WAV, 3)
    try { $voice.AudioOutputStream = $file; $null = $voice.Speak($env:VC_SAMPLE_SCRIPT) }
    finally { $file.Close() }
    """
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], env=env, check=True, timeout=30)


def save(number, label, claim, base=None, media=()):
    key = f"demo-{number:02}"
    target = ROOT / key
    if (target / "job.json").exists():
        return
    target.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    store, decision = run(claim, base) if base else run(claim)
    job = {"id": key, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "state": "completed",
           "archived": True, "label": label, "stages": store["stages"], "reviews": [],
           "media": [{**item, "url": f"/demo-media/{key}/{i}"} for i, item in enumerate(media)],
           "result": {"d": decision, "store": store, "evidences": store["evidences"],
                      "letter": letter(decision), "ms": round((time.perf_counter() - start) * 1000, 1)}}
    temp = target / "job.new"
    temp.write_text(json.dumps(job, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
    temp.replace(target / "job.json")
    score = decision["fraud_score"] if decision["fraud_assessment"] == "assessed" else decision["fraud_assessment"]
    status = [(s, store["stages"][s]["status"]) for s in ("documents","images","audio")]
    print(f"{key} {label}: {decision['route']} | {score} | {status} | errors={decision['errors']}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--photos", type=Path, help="Extracted archive (1) folder; omit for six dependency-free scenarios")
    args = p.parse_args()
    photos = []
    if args.photos:
        photos = [photo for photo in sorted((args.photos / "validation").rglob("*.jpg"))
                  if photo.is_file() and 0 < photo.stat().st_size <= 8 * 1024 * 1024]
        if len(photos) < 4:
            p.error("Il faut au moins quatre JPEG dans validation.")
        # Spread samples across the validation folder; they are not claim ground truth.
        photos = [photos[len(photos) * k // 5] for k in range(1, 5)]
    for number, label, claim in core_scenarios():
        save(number, label, claim)
    if not photos:
        return

    specifications = [
        ("PDF natif, photo et audio · dossier à vérifier", "2026-11-18", 1850, 1850, False, False,
         "This is a synthetic claim. The incident happened while parking. Please verify the repair estimate."),
        ("PDF natif, photo et audio · deux incohérences", "2026-11-12", 1250, 2600, False, False,
         "This is a synthetic claim. The incident happened while parking. The repair estimate was 900 euros."),
        ("PDF scanné, photo et audio · OCR à vérifier", "2026-11-18", 2250, 2250, True, False,
         "This is a synthetic recording. I submitted a scanned document for review."),
        ("PDF d’un autre dossier et photo · preuve écartée", "2026-11-18", 430, 2200, False, True, None),
    ]
    for number, (label, quote_date, quote, claim_amount, scan, other, voice) in enumerate(specifications, 7):
        key = f"demo-{number:02}"
        if (ROOT / key / "job.json").exists():
            continue
        folder = ROOT / key / "media"
        folder.mkdir(parents=True, exist_ok=True)
        claim_id = f"DEMO-MEDIA-{number:02}"
        archive = photos[number - 7]
        photo = f"photo-validation-{number:02}.jpg"
        if not (folder / photo).is_file():
            shutil.copyfile(archive, folder / photo)
        quote_name = "devis-synthetique-scan.pdf" if scan else "devis-synthetique.pdf"
        lines = ["DOCUMENT SYNTHETIQUE - DEMONSTRATION", f"Claim ID: {'DEMO-AUTRE-DOSSIER' if other else claim_id}",
                 f"Date du devis: {quote_date}", f"Montant total TTC: {quote} EUR"]
        if not (folder / quote_name).is_file():
            write_pdf(folder / quote_name, lines, scan)
        files = [{"name": quote_name, "kind": "pdf", "context": "Devis de démonstration généré, pas une facture réelle."},
                 {"name": photo, "kind": "image", "context": f"Archive (1) / validation / {archive.name} — photo illustrative, non liée au sinistre."}]
        if voice:
            audio = "declaration-synthetique.wav"
            if not (folder / audio).is_file():
                speak(folder / audio, voice)
            files.append({"name": audio, "kind": "audio", "context": "Voix synthétique générée pour tester la transcription."})
        claim = {"claim_id": claim_id, "policy_id": "POL-SYN-AUTO-001", "estimated_amount_eur": claim_amount,
                 "incident": {"date": "2026-11-17", "type": "collision", "description": "Sinistre fictif pour une démonstration locale."},
                 "attachments": [x["name"] for x in files]}
        save(number, label, claim, folder, files)


if __name__ == "__main__":
    main()
