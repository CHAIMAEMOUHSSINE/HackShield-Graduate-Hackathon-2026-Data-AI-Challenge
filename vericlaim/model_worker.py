"""Child-process adapters, no model downloads or cloud inference at request time."""
import contextlib
import hashlib
import importlib.metadata
import io
import json
import os
import re
import sys
import time
from pathlib import Path

from .intake import money


def version(name):
    return importlib.metadata.version(name)


def _image(data):
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as raw:
        if raw.width * raw.height > 16_000_000 or min(raw.size) < 16:
            raise ValueError("unsupported image size")
        metadata = {"format": raw.format, "exif_present": bool(raw.getexif())}
        pic = ImageOps.exif_transpose(raw).convert("RGB")
    return pic, metadata


def _ocr(pic, page, reader=None):
    import cv2
    import easyocr
    import numpy as np
    if reader is None:
        home = Path(os.environ["VC_OCR_HOME"])
        languages = os.getenv("VC_OCR_LANG", "fr,en").split(",")
        if any(x not in {"fr", "en", "ar"} for x in languages) or not home.is_dir():
            raise ValueError("invalid EasyOCR configuration")
        reader = easyocr.Reader(languages, gpu=os.getenv("VC_TORCH_DEVICE") == "cuda",
                                model_storage_directory=str(home), download_enabled=False, verbose=False)
    width, height = pic.size
    pic.thumbnail((2000, 2000))
    gray = cv2.cvtColor(np.asarray(pic), cv2.COLOR_RGB2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    sx, sy = width / pic.width, height / pic.height
    rows = []
    for quad, line, score in reader.readtext(gray, detail=1, paragraph=False, workers=0, batch_size=1)[:400]:
        rows.append([str(line)[:1500], page, [[round(float(x) * sx, 2), round(float(y) * sy, 2)] for x, y in quad],
                     round(float(score), 5), "easyocr", None])
    return rows, reader


def _pdf(data):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 12:
        raise ValueError("encrypted or oversized PDF")
    lines, ocr, rendered = [], None, None
    for p, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if len(text.strip()) >= 40 and ("total" in text.casefold() or len(text.strip()) >= 180):
            lines.extend([line, p, None, None, "native_pdf_text", None] for line in text.splitlines()[:400])
        elif os.getenv("VC_OCR_HOME"):
            import pypdfium2 as pdfium
            rendered = rendered if rendered is not None else pdfium.PdfDocument(data)
            raster = rendered[p - 1]
            scale = min(2, 1800 / max(raster.get_size()))
            rows, ocr = _ocr(raster.render(scale=scale).to_pil().convert("RGB"), p, ocr)
            lines.extend(rows)
        elif text.strip():
            lines.extend([line, p, None, None, "native_pdf_text", None] for line in text.splitlines()[:400])
    return lines


def _vision(data):
    import cv2
    import numpy as np
    from PIL import Image
    pic, meta = _image(data)
    width, height = pic.size
    pic.thumbnail((1600, 1600))
    gray = cv2.cvtColor(np.asarray(pic), cv2.COLOR_RGB2GRAY)
    focus = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    tiny = np.asarray(pic.convert("L").resize((9, 8), Image.Resampling.LANCZOS))
    bits = "".join("1" if b else "0" for b in (tiny[:, 1:] > tiny[:, :-1]).flat)
    details = {"width": width, "height": height, "dhash": f"{int(bits, 2):016x}",
               "focus_variance": round(focus, 2), "metadata": meta,
               "detections": [], "extraction_method": "raster_quality_only",
               "limitations": ["No configured detection run; not an absence-of-damage result."]}
    cfg = os.getenv("VC_YOLO_WEIGHTS")
    if not cfg:
        return details
    weights = Path(cfg).resolve()
    if not weights.is_file() or weights.suffix.lower() != ".pt":
        raise RuntimeError("local trusted checkpoint required")
    from ultralytics import YOLO
    mode = os.getenv("VC_YOLO_MODE", "coco")
    if mode not in {"coco", "damage"}:
        raise ValueError("invalid model mode")
    model = YOLO(str(weights), task="detect")
    if mode == "damage":
        accepted = {"dent", "scratch", "crack", "broken glass", "broken light", "bumper damage"}
        names = {str(v).replace("_", " ").casefold() for v in model.names.values()}
        if not names or not names <= accepted:
            raise ValueError("checkpoint classes not approved for damage")
    res = model.predict(pic, verbose=False, imgsz=640, conf=.25, max_det=30,
                        device=os.getenv("VC_TORCH_DEVICE", "cpu"))[0]
    sx, sy = width / pic.width, height / pic.height
    for xyxy, cls, conf in zip(res.boxes.xyxy.tolist(), res.boxes.cls.tolist(), res.boxes.conf.tolist()):
        if mode == "coco" and str(res.names[int(cls)]) not in {"car", "truck", "bus", "motorcycle", "bicycle"}:
            continue
        details["detections"].append({"label": str(res.names[int(cls)]), "bounding_box":
                                      [round(xyxy[i] * (sx if i % 2 == 0 else sy), 2) for i in range(4)],
                                      "confidence": round(conf, 5), "confidence_type": "detector_score"})
    with weights.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    details.update(extraction_method=f"yolov8_{mode}", model_version=f"ultralytics {version('ultralytics')} / {digest}",
                   limitations=["COCO: vehicle objects only, not damage." if mode == "coco" else
                                "Checkpoint accuracy not established by VeriClaim.",
                                "No detection is not proof of no damage; no causality or cost inferred.",
                                "Image relevance and quality require human verification."])
    return details


def _transcribe(data):
    from faster_whisper import WhisperModel
    import av
    import numpy as np
    local = Path(os.environ["VC_WHISPER_PATH"]).resolve()
    if not (local / "model.bin").is_file():
        raise RuntimeError("local Whisper model required")
    # Decode explicitly: Faster-Whisper 1.2.1 calls a removed PyAV keyword on current wheels.
    # Work on a mono 16 kHz copy and bound decoded data before concatenation.
    blocks, length = [], 0
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    with av.open(io.BytesIO(data), mode="r") as container:
        if not container.streams.audio:
            raise ValueError("no audio stream")
        from itertools import chain
        for frame in chain(container.decode(audio=0), [None]):
            for converted in resampler.resample(frame):
                pcm = converted.to_ndarray().reshape(-1)
                length += pcm.size
                if length > 180 * 16000:
                    raise ValueError("audio duration exceeds 180 seconds")
                blocks.append(pcm)
    samples = np.concatenate(blocks).astype(np.float32) / 32768 if blocks else np.empty(0, dtype=np.float32)
    if not 1 <= len(samples) / 16000 <= 180:
        raise ValueError("audio duration must be between 1 and 180 seconds")
    device = os.getenv("VC_WHISPER_DEVICE", "cpu")
    model = WhisperModel(str(local), device=device, compute_type="int8" if device == "cpu" else "float16",
                         cpu_threads=2, local_files_only=True)
    start = time.perf_counter()
    segments, info = model.transcribe(samples, beam_size=3, vad_filter=True, condition_on_previous_text=False)
    rows = []
    for s in segments:
        text = s.text.strip()
        candidates = [{"field_name": "iso_date_candidate", "original_value": x.group(0)}
                      for x in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", text)]
        # Only explicit estimate wording, not any number heard in a sentence.
        for match in re.finditer(
                r"(?:repair estimate|repair quote|devis(?: de réparation)?)\s+(?:is|was|of|de|est de|était de)\s+"
                r"([0-9]+(?:[ \u00a0\u202f][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:euros?\b|eur\b|€)", text, re.I):
            try:
                raw = re.sub(r"\s+", "", match[1]).replace(",", ".")
                candidates.append({"field_name": "declared_quote_eur_candidate", "original_value": match[0],
                                   "normalized_value": money(raw), "validation_status": "uncertain"})
            except ValueError:
                continue
        rows.append({"start_timestamp": round(s.start, 3), "end_timestamp": round(s.end, 3),
                     "text": text, "avg_logprob": round(s.avg_logprob, 5),
                     "no_speech_prob": round(s.no_speech_prob, 5),
                     "uncertain": s.avg_logprob < -1 or s.no_speech_prob > .6,
                     "entities": candidates})
    with (local / "model.bin").open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"extraction_method": "faster_whisper", "model_version": f"faster-whisper {version('faster-whisper')} / {digest}",
            "language": info.language if rows else None, "language_score": info.language_probability if rows else None,
            "audio_seconds": round(len(samples) / 16000, 3), "segments": rows,
            "waveform": [round(float(np.abs(x).max()), 3) for x in np.array_split(samples, 80)],
            "inference_ms": round((time.perf_counter() - start) * 1000, 1),
            "limitations": ["Transcript and entities require verification; log probabilities are not calibrated.",
                            "Darija and code-switching accuracy not evaluated; speech is not a fraud indicator."]}


def main():
    task = sys.argv[1]
    data = sys.stdin.buffer.read(8 * 1024 * 1024 + 1)
    with contextlib.redirect_stdout(sys.stderr):
        if task == "ocr":
            rows, _ = _ocr(_image(data)[0], 1)
            out = rows
        else:
            out = {"pdf": _pdf, "image": _vision, "audio": _transcribe}[task](data)
    print(json.dumps(out, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
