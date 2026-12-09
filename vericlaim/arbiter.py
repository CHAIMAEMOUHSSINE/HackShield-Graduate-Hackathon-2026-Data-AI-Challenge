"""Pure rules over structured facts; no filesystem, model, or network access."""
import json
from decimal import Decimal

from .policy import clause_role

REVIEW_THRESHOLD = Decimal(".50")
WEIGHTS = {"estimate_predates_incident": Decimal(".50"), "amount_mismatch": Decimal(".40")}


def assess(store, *, aggregate="bounded", relevance=True):
    """Use relevance/validation before comparison. Off switches are offline ablations."""
    records = store["evidences"]
    incident = next((e for e in records if e["evidence_id"] == "ev-form-incident"), None)
    quotes = [e for e in records if e["source_type"] == "pdf"]
    selected = [e for e in quotes if e["attributes"]["validation_status"] == "validated"
                and (not relevance or e["attributes"]["relevance_status"] == "relevant")]
    distinct = {(q["attributes"]["date"], q["attributes"]["amount_eur"]) for q in selected}
    findings = []
    chosen = selected[0] if len(distinct) == 1 else None
    threshold = REVIEW_THRESHOLD

    def finding(rule, description, evidence, values, weight=Decimal(0), affects=False, status="confirmed_contradiction"):
        findings.append({"finding_id": f"finding-{len(findings)+1}", "rule_id": rule,
                         "description": description, "compared_values": values,
                         "evidence_ids": [e["evidence_id"] for e in evidence], "status": status,
                         "severity": "material" if affects else "informative",
                         "reliability": "checked" if affects else "not_decision_grade",
                         "relevance": "checked" if affects and relevance else "not_established",
                         "affects_payment": affects, "affects_coverage": False,
                         "affects_fraud_score": bool(weight), "weight": float(weight),
                         "signal_strength": 1 if weight else 0, "contribution": float(weight),
                         "recommended_action": "Vérifier les pièces et confirmer le lien avec le sinistre.",
                         "limitations": ["An inconsistency is not proof of intent."]})

    for q in quotes:
        a = q["attributes"]
        if a["relevance_status"] != "relevant" or a["validation_status"] != "validated":
            finding("quote_not_selected", "Devis conservé mais non utilisé pour la décision.",
                    [q], {"relevance": a["relevance_status"], "validation": a["validation_status"]},
                    status="irrelevant" if a["relevance_status"] == "irrelevant" else "uncertain")
    damage = [e for e in records if e["source_type"] == "image" and e["attributes"].get("supports_damage")
              and e["attributes"]["relevance_status"] == "relevant"]
    if len(distinct) > 1:
        finding("conflicting_quotes", "Plusieurs devis liés, avec dates ou montants différents.", selected,
                {"quotes": [{"date": q["attributes"]["date"], "amount_eur": q["attributes"]["amount_eur"]}
                            for q in selected]}, affects=True, status="potential_inconsistency")
    is_collision = incident and incident["attributes"]["type"] == "collision"
    if chosen and incident and (is_collision or not relevance):
        f, q = incident["attributes"], chosen["attributes"]
        if q["date"] < f["date"]:
            finding("estimate_predates_incident", "Le devis lié est antérieur à la date déclarée du sinistre.",
                    [incident, chosen], {"incident_date": f["date"], "quote_date": q["date"]},
                    WEIGHTS["estimate_predates_incident"], True)
        claimed, quoted = Decimal(f["amount_eur"]), Decimal(q["amount_eur"])
        if claimed > quoted * Decimal("1.20"):
            finding("amount_mismatch", "L’estimation déclarée dépasse de plus de 20 % le devis lié.",
                    [incident, chosen], {"claimed_eur": f["amount_eur"], "quote_eur": q["amount_eur"]},
                    WEIGHTS["amount_mismatch"], True)
        if not any(x["affects_fraud_score"] for x in findings):
            finding("quote_checks_passed", "Aucune alerte détectée par les deux contrôles du devis.",
                    [incident, chosen], {"quote_date": q["date"], "quote_eur": q["amount_eur"]},
                    status="informative")
        for record in (r for r in records if r["source_type"] == "audio"):
            for segment in record["attributes"].get("segments", []):
                if segment.get("uncertain"):
                    continue
                for entity in segment.get("entities", []):
                    value = entity.get("normalized_value")
                    if entity["field_name"] == "declared_quote_eur_candidate" and value and value != q["amount_eur"]:
                        finding("audio_quote_candidate", "Montants de devis différents dans la transcription et le document : à vérifier.",
                                [record, chosen], {"candidate_eur": value, "quote_eur": q["amount_eur"],
                                                   "audio_start": segment["start_timestamp"],
                                                   "audio_end": segment["end_timestamp"]},
                                status="potential_inconsistency")

    missing = ([] if incident else ["incident"]) + ([] if chosen else ["linked_validated_quote"])
    if not damage:
        missing.append("damage_evidence")
    assessment = "assessed" if chosen and (damage or any(x["affects_fraud_score"] for x in findings)) else "insufficient"
    if incident and incident["attributes"]["type"] == "mechanical_failure" and relevance:
        assessment = "not_applicable"
    if not is_collision and assessment != "not_applicable" and relevance:
        assessment = "insufficient"
    signals = [f["rule_id"] for f in findings if f["affects_fraud_score"]]
    values = [WEIGHTS[s] for s in signals]
    if aggregate == "bounded":
        keep = Decimal(1)
        for x in values:
            keep *= 1 - x
        score = 1 - keep
        formula = "1 - product(1 - contribution)"
    elif aggregate == "additive":
        score = min(Decimal(1), sum(values))
        formula = "min(1, sum(contribution))"
    else:
        raise ValueError("unknown aggregation")
    store["fraud"] = {"score": float(score), "signals": signals, "assessment": assessment,
                      "method": aggregate, "formula": formula, "threshold": float(threshold)}
    store["findings"] = findings
    store["completeness"] = {"status": "not_applicable" if assessment == "not_applicable" else
                             "incomplete" if missing or store["errors"] else "complete",
                             "missing": [] if assessment == "not_applicable" else missing}
    store["consistency"] = {"status": "inconsistent" if signals else
                            "ambiguous" if missing or store["errors"] else "consistent",
                            "issues": signals + (["conflicting_quotes"] if len(distinct) > 1 else [])}
    return chosen, damage


def analyse(store, **options):
    assess(store, **options)
    return store


def abstention(store, errors):
    return {"claim_id": store["claim_id"], "decision": "undetermined", "route": "human_review",
            "fraud_score": 0.0, "fraud_risk": "unknown", "fraud_signals": [], "fraud_assessment": "insufficient",
            "eligible_amount_eur": None, "compensation": None, "citations": [], "confidence": 0.0,
            "errors": list(errors), "needs_human_review": True, "coverage": "undetermined",
            "completeness": {"status": "unverified", "missing": []},
            "explanation": "Aucune décision publiée : le dossier doit être vérifié."}


def arbitrate(store, *, aggregate="bounded", relevance=True):
    from copy import deepcopy
    store = deepcopy(store)
    quote, images = assess(store, aggregate=aggregate, relevance=relevance)
    E = {e["evidence_id"]: e for e in store["evidences"]}
    form, policy = E.get("ev-form-incident"), E.get("ev-form-policy")
    out = abstention(store, store.get("errors", []))
    fraud = store["fraud"]
    out.update(fraud_score=fraud["score"], fraud_signals=fraud["signals"],
               fraud_assessment=fraud["assessment"], completeness=store["completeness"])
    if fraud["assessment"] == "assessed":
        out["fraud_risk"] = "high" if Decimal(str(fraud["score"])) >= REVIEW_THRESHOLD else "low"
    elif fraud["assessment"] == "not_applicable":
        out["fraud_risk"] = "low"  # legacy official 004 label; UI emphasizes not assessed for payment
    if not form or not policy:
        return out

    complete_contract = [r for r in E.values() if r["source_type"] == "contract"]
    # Unknown/extra wording could supersede recognized terms; do not pay or deny automatically.
    if any(clause_role(r["claim"]) != r["attributes"].get("role") or not clause_role(r["claim"])
           for r in complete_contract):
        out["errors"].append("policy_unverified")
        return out
    clauses = {}
    for row in complete_contract:
        role = row["attributes"]["role"]
        if role in clauses:
            out["errors"].append("policy_ambiguous")
            return out
        clauses[role] = row
    base = [form["evidence_id"], policy["evidence_id"]]

    def done(why, roles=(), ids=(), **fields):
        if not all(r in clauses for r in roles):
            out["errors"].append("policy_clause_missing")
            return out
        risks = [key for row in store["findings"] if row["affects_fraud_score"] for key in row["evidence_ids"]]
        out.update(explanation=why, **fields)
        out["citations"] = list(dict.fromkeys(base + list(ids) + risks +
                            [v for r in roles for v in (clauses[r]["evidence_id"], clauses[r]["attributes"]["clause"])]))
        out["needs_human_review"] = out["route"] != "automatic"
        return out

    f, p = form["attributes"], policy["attributes"]
    if f["type"] == "mechanical_failure" and (p["from"] and p["from"] <= f["date"] <= p["to"]):
        return done("La panne mécanique déclarée sans collision relève de l’exclusion.",
                    ["exclusion"], decision="not_covered", coverage="not_covered", route="automatic", confidence=1.0)
    if out["completeness"]["status"] != "complete":
        return done("Preuves manquantes, non reliées ou non vérifiées : compléter le dossier.",
                    ["completeness"], [e["evidence_id"] for e in images] + ([quote["evidence_id"]] if quote else []))
    ids = [quote["evidence_id"], *[i["evidence_id"] for i in images]]
    # Contract applicability precedes payment and does not use the score as a coverage proxy.
    if f["type"] != "collision" or not p["collision"] or not (
            p["legacy_sample"] or p["from"] and p["from"] <= f["date"] <= p["to"]):
        return done("Applicabilité de la garantie non établie : vérifier la police et l’événement.", ["collision"], ids)
    if out["fraud_risk"] == "high":
        return done("Contradiction matérielle à vérifier. Ce n’est pas une preuve de fraude.",
                    ["collision", "fraud"], ids, route="fraud_review")
    if fraud["signals"]:
        return done("Écart financier à vérifier avant d’établir le paiement.", ["collision"], ids)
    if "deductible" not in clauses:
        return done("La règle de franchise n’est pas vérifiée.", ["deductible"], ids)
    claimed = Decimal(f["amount_eur"])
    quoted = Decimal(quote["attributes"]["amount_eur"])
    deductible = Decimal(p["deductible_eur"])
    eligible = min(claimed, quoted)
    payment = max(Decimal("0.00"), eligible - deductible)
    calc = {"currency": "EUR", "declared_estimate": str(claimed), "validated_quote": str(quoted),
            "eligible_before_deductible": str(eligible), "deductible": str(deductible), "final": str(payment),
            "steps": ["Candidate eligible amount capped at declared repair estimate for this prototype.",
                      "Subtract the policy deductible; floor at zero."],
            "limitations": ["Prototype eligibility cap; not a policy limit."],
            "evidence_ids": base + [quote["evidence_id"], clauses["deductible"]["evidence_id"]],
            "clause_id": clauses["deductible"]["attributes"]["clause"]}
    return done(f"Collision couverte. Montant après franchise : {payment} EUR." +
                (" Exemple historique : dates de police non fournies." if p["legacy_sample"] else ""),
                ["collision", "deductible"], ids, decision="covered", coverage="covered", route="automatic",
                eligible_amount_eur=float(payment), compensation=calc, confidence=0.8 if p["legacy_sample"] else 1.0)


def validate(decision, store):
    """Reject invented citations and noncanonical claims, fields, clauses or arithmetic."""
    if not isinstance(decision, dict) or not isinstance(decision.get("citations"), list) or any(
        not isinstance(item, str) for item in decision["citations"]
    ):
        return ["decision_schema_invalid"]
    evidence = store["evidences"]
    known = {r["evidence_id"] for r in evidence}
    known |= {r["attributes"].get("clause") for r in evidence if r["source_type"] == "contract"}
    missing = [c for c in decision.get("citations", []) if c not in known]
    if missing:
        return missing
    if any(r.get("attributes", {}).get("owner_claim_id") != store["claim_id"] for r in evidence):
        return ["wrong_claim_evidence"]
    expected = arbitrate(store)
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    try:
        return [] if canonical(decision) == canonical(expected) else ["unsupported_decision_statement"]
    except (TypeError, ValueError):
        return ["decision_schema_invalid"]
