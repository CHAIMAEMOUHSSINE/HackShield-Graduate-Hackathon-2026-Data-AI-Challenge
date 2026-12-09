"""Validateur minimal (bibliotheque standard) du contrat contracts/evidence-store.schema.json."""
import json, math, re
from pathlib import Path

SCHEMA = json.loads((Path(__file__).resolve().parent.parent / "contracts/evidence-store.schema.json").read_text(encoding="utf-8"))
TYPES = {"object": dict, "array": list, "string": str, "number": (int, float)}

def check(x, s=SCHEMA, at="$"):
    errs = []
    if "type" in s and (not isinstance(x, TYPES[s["type"]]) or
                        s["type"] == "number" and (isinstance(x, bool) or isinstance(x, float) and not math.isfinite(x))):
        return [f"{at}: type {s['type']} attendu"]
    if "enum" in s and x not in s["enum"]:
        errs.append(f"{at}: valeur hors enum")
    if "pattern" in s and not re.search(s["pattern"], x):
        errs.append(f"{at}: motif invalide")
    if "minimum" in s and x < s["minimum"] or "maximum" in s and x > s["maximum"]:
        errs.append(f"{at}: hors bornes")
    if isinstance(x, dict):
        errs += [f"{at}.{k}: manquant" for k in s.get("required", []) if k not in x]
        for k, sub in s.get("properties", {}).items():
            if k in x:
                errs += check(x[k], sub, f"{at}.{k}")
    if isinstance(x, list) and "items" in s:
        for i, v in enumerate(x):
            errs += check(v, s["items"], f"{at}[{i}]")
    return errs


def validate_store(store):
    """Official schema plus uniqueness and claim ownership for the internal handoff."""
    errors = check(store)
    if errors:
        return errors
    seen = set()
    for record in store["evidences"]:
        key = record["evidence_id"]
        if key in seen:
            errors.append(f"duplicate evidence: {key}")
        seen.add(key)
        attrs = record.get("attributes", {})
        if attrs.get("owner_claim_id") != store["claim_id"]:
            errors.append(f"wrong evidence owner: {key}")
        if attrs.get("relevance_status") not in {"relevant", "irrelevant", "uncertain"}:
            errors.append(f"invalid relevance: {key}")
        if attrs.get("validation_status") not in {"validated", "observed", "uncertain", "processing_failed"}:
            errors.append(f"invalid validation status: {key}")
        if record["source_type"] == "contract" and not isinstance(attrs.get("clause"), str):
            errors.append(f"missing clause: {key}")
    return errors
