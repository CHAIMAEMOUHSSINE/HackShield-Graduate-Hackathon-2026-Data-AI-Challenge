"""Run optional real inference on explicitly synthetic/public smoke inputs, not a benchmark."""
import argparse
import json
import re
import tempfile
import time
from pathlib import Path

from vericlaim.pipeline import run


def edits(reference, output):
    row = list(range(len(output) + 1))
    for i, a in enumerate(reference, 1):
        new = [i]
        for j, b in enumerate(output, 1):
            new.append(min(new[j - 1] + 1, row[j] + 1, row[j - 1] + (a != b)))
        row = new
    return row[-1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--photo", type=Path, help="Public, licensed smoke photo")
    p.add_argument("--speech", type=Path, help="Synthetic/reference speech audio")
    p.add_argument("--speech-reference", help="Optional synthetic reference for per-sample word error counting")
    p.add_argument("--ocr", action="store_true", help="Render a synthetic quote page and OCR it")
    p.add_argument("--scanned-pdf", action="store_true", help="For --ocr, use an image-only PDF")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        attachments = []
        if args.ocr:
            from PIL import Image, ImageDraw, ImageFont
            image = Image.new("RGB", (1150, 390), "white")
            draw = ImageDraw.Draw(image)
            font = ImageFont.load_default(size=39)
            draw.multiline_text((56, 42), "Claim ID: SMOKE-01\nDate du devis: 2026-11-18\nMontant total TTC: 1850 EUR",
                                fill="black", font=font, spacing=26)
            name = "quote.pdf" if args.scanned_pdf else "quote.png"
            image.save(root / name)
            attachments.append({"path": name, "type": "document"})
        for source, name in ((args.photo, "photo"), (args.speech, "speech")):
            if source:
                dest = root / (name + source.suffix.lower())
                dest.write_bytes(source.read_bytes())
                attachments.append(dest.name)
        if not attachments:
            p.error("provide at least one modality")
        c = {"claim_id": "SMOKE-01", "estimated_amount_eur": 1850, "policy_id": "POL-SYN-AUTO-001",
             "incident": {"date": "2026-11-17", "type": "collision", "description": "Synthetic smoke input."},
             "attachments": attachments}
        start = time.perf_counter()
        store, d = run(c, root)
        output = {"wall_ms": round((time.perf_counter() - start) * 1000, 1), "stages": store["stages"],
                  "evidence": [e for e in store["evidences"] if e["source_type"] in {"pdf", "image", "audio"}],
                  "decision": d}
        if args.speech_reference:
            audio = next((e for e in output["evidence"] if e["source_type"] == "audio"), None)
            if audio and "segments" in audio["attributes"]:
                text = " ".join(row["text"] for row in audio["attributes"]["segments"])
                tokenize = lambda s: re.findall(r"[^\W_]+", s.casefold())
                ref, pred = tokenize(args.speech_reference), tokenize(text)
                if ref:
                    dist = edits(ref, pred)
                    output["speech_smoke"] = {"reference_words": len(ref), "hypothesis_words": len(pred),
                                              "word_edits": dist, "wer": dist / len(ref),
                                              "scope": "one synthetic sample, case/punctuation normalized"}
        args.out.parent.mkdir(exist_ok=True, parents=True)
        args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        print(json.dumps({"stages": output["stages"], "wall_ms": output["wall_ms"], "errors": d["errors"]}))
        return 1 if d["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
