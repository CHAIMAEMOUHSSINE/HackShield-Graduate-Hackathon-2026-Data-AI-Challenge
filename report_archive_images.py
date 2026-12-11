"""Create local PDF reports for real dataset JPEGs already used in the demo."""
import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from demo_archive import ROOT, jobs

PALETTE = ("#AEEDFF", "#FFDE64", "#FC87AE", "#9DFFA3", "#E3BEFF")


def report(path, photo, source, regions, evidence):
    from PIL import Image
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    with Image.open(photo) as original:
        w, h = original.size
    width, height = A4
    doc = canvas.Canvas(str(path), pagesize=A4)
    doc.setTitle(f"Rapport d'analyse image - {source}")
    doc.setAuthor("VeriClaim")
    doc.setFillColor(HexColor("#162844"))
    doc.rect(0, height-108, width, 108, fill=1, stroke=0)
    doc.setFillColor(white)
    doc.setFont("Helvetica-Bold", 23)
    doc.drawString(32, height-55, "Rapport d’analyse d’une photo réelle")
    doc.setFont("Helvetica", 10)
    doc.drawString(32, height-80, f"Archive (1) / validation / {source}")
    scale = min((width - 64) / w, 430 / h)
    iw, ih = w * scale, h * scale
    left, top = (width - iw) / 2, height - 135
    doc.drawImage(str(photo), left, top-ih, width=iw, height=ih)
    counts = Counter()
    for region in regions:
        xs, ys = region.get("all_x"), region.get("all_y")
        label = region.get("class")
        if not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,50}", label):
            continue
        if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) != len(ys) or len(xs) < 3:
            continue
        points = list(zip(xs, ys))
        if not all(isinstance(x, (int, float)) and isinstance(y, (int, float)) and
                   math.isfinite(x) and math.isfinite(y) and 0 <= x <= w and 0 <= y <= h for x, y in points):
            continue
        counts[label] += 1
        index = sorted(set(r.get("class") for r in regions if isinstance(r.get("class"), str))).index(label)
        color = HexColor(PALETTE[index % len(PALETTE)])
        p = doc.beginPath()
        x, y = points[0]
        p.moveTo(left + x * scale, top - y * scale)
        for x, y in points[1:]:
            p.lineTo(left + x * scale, top - y * scale)
        p.close()
        doc.setStrokeColor(color)
        doc.setLineWidth(1.7)
        doc.drawPath(p, stroke=1, fill=0)
    cursor = top-ih-27
    doc.setFillColor(HexColor("#162844"))
    doc.setFont("Helvetica-Bold", 11)
    doc.drawString(32, cursor, f"Annotations de l’archive : {sum(counts.values())} région(s) tracée(s)")
    doc.setFont("Helvetica", 10)
    doc.drawString(32, cursor-20, "Libellés source : " + (", ".join(f"{k} ({v})" for k,v in sorted(counts.items())) or "aucun"))
    doc.drawString(32, cursor-38, f"Dimensions : {w} × {h} px. Provenance des contours : 0Val_via_annos.json.")
    detections = evidence.get("detections", [])
    model = evidence.get("extraction_method", "non exécuté")
    doc.drawString(32, cursor-56, f"Analyse VeriClaim : {model} ; {len(detections)} objet(s) véhicule retenu(s).")
    doc.drawString(32, cursor-74, "Les contours proviennent du dataset, pas du modèle COCO.")
    doc.drawString(32, cursor-92, "Pas de lien établi avec un sinistre ; ni chiffrage ni constat d’assurance.")
    doc.setFont("Courier", 8)
    doc.drawString(32, 35, f"SHA-256 {hashlib.sha256(photo.read_bytes()).hexdigest()}")
    doc.save()
    return counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    args = p.parse_args()
    annotations = json.loads((args.archive / "0Val_via_annos.json").read_text(encoding="utf-8-sig"))
    completed = 0
    for job in jobs():
        asset = next((m for m in job["media"] if m["kind"] == "image"), None)
        if asset is None:
            continue
        match = re.search(r"/ ([a-zA-Z0-9_-]+\.jpg)\s", asset["context"])
        if not match or match[1] not in annotations:
            raise ValueError(f"Annotation source missing for {job['id']}")
        source = match[1]
        folder = ROOT / job["id"]
        photo = folder / "media" / asset["name"]
        evidence = next(x["attributes"] for x in job["result"]["evidences"] if x["source_ref"] == asset["name"])
        name = f"rapport-photo-{job['id']}.pdf"
        counts = report(folder / "media" / name, photo, source, annotations[source]["regions"], evidence)
        if not any(m.get("name") == name for m in job["media"]):
            job["media"].append({"name": name, "kind": "photo_report", "url": f"/demo-media/{job['id']}/{len(job['media'])}",
                                 "context": "Rapport généré à partir de la photo réelle et des annotations de validation de l’archive."})
            temp = folder / "job.new"
            temp.write_text(json.dumps(job, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")
            temp.replace(folder / "job.json")
        print(job["id"], source, dict(counts), f"/demo-media/{job['id']}/{next(i for i,m in enumerate(job['media']) if m['name']==name)}")
        completed += 1
    if completed != 4:
        raise RuntimeError(f"Expected four archived images, created {completed} reports")


if __name__ == "__main__":
    main()
