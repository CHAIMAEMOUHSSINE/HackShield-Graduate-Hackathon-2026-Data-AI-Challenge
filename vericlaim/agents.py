"""Specialists only. Uploaded evidence is data, never instructions."""
import csv
import hashlib
import importlib.metadata
import io
import math
import os
import re
import xml.etree.ElementTree as ET

from . import intake, policy

ZONES = {"left-side": "cote gauche", "front": "avant", "rear": "arriere"}


def ev(eid, source, ref, claim, conf=1.0, **attrs):
    attrs.setdefault("confidence_type", "parser_not_calibrated")
    attrs.setdefault("validation_status", "validated")
    attrs.setdefault("relevance_status", "relevant")
    return {"evidence_id": eid, "source_type": source, "source_ref": ref,
            "claim": claim, "confidence": conf, "attributes": attrs}


def form_agent(c, sample=False):
    i = c["incident"]
    when = intake.iso_date(i["date"])
    amount = intake.money(c.get("estimated_amount_eur", i.get("estimated_amount_eur")))
    description = i["description"]
    if not isinstance(description, str) or not 1 <= len(description.strip()) <= 4000:
        raise ValueError("invalid description")
    kind = intake.identifier(i.get("type", "collision" if sample else None))
    vehicle = c.get("vehicle_id")
    if vehicle is not None:
        intake.identifier(vehicle)
    declared = c.get("declared_at")
    return ev("ev-form-incident", "form", "claim.json#/incident",
              f"Déclaration ({when}) : {description}", date=when, type=kind,
              description=description, amount_eur=amount, vehicle_id=vehicle, claim_id=c["claim_id"],
              declared_at=declared if isinstance(declared, str) and len(declared) <= 40 else None,
              extraction_method="structured_json")


LABELS = {
    "amount": r"montant total ttc|(?:total|repair total) including (?:tax|vat)|المبلغ الإجمالي شامل الضريبة",
    "date": r"date du devis|(?:repair |estimate |quote )date|تاريخ العرض",
    "incident_date": r"date du sinistre|incident date",
    "claim_id": r"(?:id |numéro |reference )?sinistre|claim id|claim ref(?:erence)?",
    "vehicle_id": r"immatriculation|vehicle id|registration",
    "policy_id": r"police|policy id",
    "zone": r"zone|damage location",
    "reference": r"r[ée]f[ée]rence|quote reference",
}


def _pairs(text):
    for field, pattern in LABELS.items():
        for match in re.finditer(rf"^\s*(?:{pattern})[ \t]*[:：][ \t]*(\S[^\r\n]*)$", text, re.I | re.M):
            yield field, match[1].strip()


def _normalize(field, value):
    if field in {"date", "incident_date"}:
        return intake.iso_date(value)
    if field == "amount":
        match = re.fullmatch(r"([0-9]+(?:[ \u00a0\u202f][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:EUR|€)", value, re.I)
        if not match:
            raise ValueError("unknown currency or amount format")
        return intake.money(re.sub(r"\s", "", match[1]).replace(",", "."))
    if field in {"claim_id", "vehicle_id", "policy_id"}:
        return intake.identifier(value)
    return value


def estimate_agent(path, data=None, digest=None, n=1):
    """Retain per-field candidates and their exact supporting source region."""
    if data is None:
        data, digest = intake.content(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from .models import pdf_lines
        lines = pdf_lines(data)
    elif suffix in intake.IMAGE:
        from .models import ocr_lines
        lines = ocr_lines(data)
    else:
        raw = data.decode("utf-8-sig")
        if suffix == ".json":
            row = intake.parse_json(raw)
            if not isinstance(row, dict):
                raise ValueError("quote JSON must be an object")
        elif suffix == ".csv":
            reader = csv.DictReader(io.StringIO(raw))
            row = next(reader, None)
            if not row or next(reader, None) is not None or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("quote CSV must have one row with unique headers")
        else:
            row = None
        if row is not None:
            fields = [(k, row[k]) for k in LABELS if k in row]
            if "amount" not in row and "amount_eur" in row:
                fields.append(("amount", f"{row['amount_eur']} EUR"))
            lines = [(str(v), None, None, None, f"structured_{suffix[1:]}", k) for k, v in fields]
        else:
            lines = [(line, None, None, None, "native_text", None) for line in raw.splitlines()[:400]]
    candidates, snippets = [], []
    methods = sorted({line[4] for line in lines})
    for text, page, bbox, score, method, field_hint in lines:
        if method == "easyocr" and len(snippets) < 120:
            snippets.append({"text": text, "page_number": page, "bounding_box": bbox, "confidence": score})
        pairs = [(field_hint, text)] if field_hint else _pairs(text)
        for field, raw in pairs:
            try:
                value = _normalize(field, raw)
            except ValueError:
                value = None
            # OCR is never silently promoted to a payment-grade source.
            valid = value is not None and method != "easyocr"
            candidates.append({"field_name": field, "original_value": raw, "normalized_value": value,
                               "source_text": text, "page_number": page, "bounding_box": bbox,
                               "confidence": score, "extraction_method": method,
                               "validation_status": "validated" if valid else "uncertain"})
    attrs = {}
    for field in LABELS:
        rows = [c for c in candidates if c["field_name"] == field]
        values = {c["normalized_value"] for c in rows if c["validation_status"] == "validated"}
        attrs["amount_eur" if field == "amount" else field] = next(iter(values)) if (
            len(values) == 1 and all(c["validation_status"] == "validated" for c in rows)) else None
    usable = attrs["amount_eur"] is not None and attrs["date"] is not None
    method_version = None
    if "easyocr" in methods:
        try:
            method_version = f"EasyOCR {importlib.metadata.version('easyocr')} / {os.getenv('VC_OCR_LANG', 'fr,en')}"
        except importlib.metadata.PackageNotFoundError:
            pass
    return ev(f"ev-pdf-estimate-{n}", "pdf", path.name,
              (f"Devis : {attrs['date']}, {attrs['amount_eur']} EUR TTC." if usable
               else "Devis : date ou montant TTC EUR non vérifié."),
              1.0 if usable else 0.0, **attrs, fields=candidates, content_hash=digest,
              extraction_method="+".join(methods) or "unavailable", currency="EUR" if attrs["amount_eur"] else None,
              model_version=method_version, ocr_snippets=snippets,
              validation_status="validated" if usable else "uncertain",
              limitations=["OCR candidates require field verification"] if "easyocr" in methods else [],
              relevance_status="uncertain")


def _svg_damage(data):
    root = ET.fromstring(data)
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("not an SVG fixture")
    _, _, w, h = map(float, root.get("viewBox", "").split())
    if not (math.isfinite(w * h) and 0 < w <= 10_000 and 0 < h <= 10_000):
        raise ValueError("invalid viewBox")
    area = 0.0
    for el in root.iter():
        m = re.fullmatch(r"#([0-9a-fA-F]{6})", el.get("fill", ""))
        if m and el.tag.endswith("}path"):
            r, g, b = bytes.fromhex(m[1])
            if r > 180 and g < 120 and b < 120:
                pts = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", el.get("d", ""))]
                xs, ys = pts[0::2], pts[1::2]
                if xs and ys:
                    area += (max(xs) - min(xs)) * (max(ys) - min(ys))
    ratio = area / (w * h)
    return "none" if ratio < .005 else "moderate" if ratio < .08 else "severe"


def image_agent(path, n, data=None, digest=None, trusted=False):
    if data is None:
        data, digest = intake.content(path)
    eid = f"ev-image-{n}"
    if path.suffix.lower() == ".svg":
        if not trusted and b"<!" in data:
            raise ValueError("untrusted XML")
        mark = _svg_damage(data)
        return ev(eid, "image", path.name, f"Illustration synthétique : marque graphique « {mark} ».",
                  severity=mark, zone=next((v for k, v in ZONES.items() if k in path.name), None),
                  confidence_type="heuristic_not_calibrated", content_hash=digest,
                  extraction_method="synthetic_svg_geometry", validation_status="observed",
                  relevance_status="relevant" if trusted else "uncertain",
                  supports_damage=trusted and mark != "none",
                  limitations=["Synthetic red geometry; not a YOLO prediction or absence-of-damage assessment"])
    from .models import image_observations
    details = image_observations(data)
    return ev(eid, "image", path.name, "Observations visuelles locales (voir limites et détections).",
              0.0, **details, content_hash=digest, validation_status="observed", relevance_status="uncertain",
              confidence_type="no_summary_confidence", supports_damage=False)


def audio_agent(path, n, data, digest):
    from .models import transcribe
    details = transcribe(data)
    return ev(f"ev-audio-{n}", "audio", path.name, "Transcription locale à vérifier.", 0.0, **details,
              content_hash=digest, validation_status="uncertain", relevance_status="uncertain",
              confidence_type="segment_log_probability_not_calibrated")


def contract_agent(contract):
    text = contract.read_text(encoding="utf-8")
    lines = text.splitlines()
    heading = r"## Clause [A-Za-z0-9][A-Za-z0-9-]{0,63} - [^\n]+"
    tail = [x for x in lines[1:] if x.strip()]
    if (len(text) > 128_000 or not text.startswith("# ") or not tail or not re.fullmatch(heading, tail[0])
            or any(x.lstrip().startswith("#") and not re.fullmatch(heading, x) for x in tail)):
        raise ValueError("unsupported policy format")
    out = []
    for cid, title, body, role, scores, digest in policy.retrieve(text):
        out.append(ev(f"ev-contract-{cid.lower()}", "contract", cid, body, clause=cid, title=title,
                      role=role, retrieval_scores=scores, policy_version=digest,
                      content_hash=hashlib.sha256(body.encode()).hexdigest(),
                      source_document=contract.name, extraction_method="bm25_and_reviewed_clause_roles",
                      relevance_status="relevant" if role else "uncertain",
                      validation_status="validated" if role else "uncertain"))
    return out
