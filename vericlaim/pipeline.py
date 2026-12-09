"""Shared deterministic pipeline for the CLI and the loopback web app."""
import json
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import agents, arbiter, intake, schema

DATA = Path(__file__).resolve().parent.parent / "data"
PACK = DATA / "synthetic-dataset"
SAMPLE = DATA / "sample-claim"
CONTRACT = PACK / "contracts/auto-policy-synthetic.md"
ASSETS = frozenset(SAMPLE / name for name in ("damage-front-bumper.svg", "damage-rear-view.svg",
                                             "damage-left-side.svg", "repair-estimate.txt"))
STAGES = ("form", "policy", "documents", "images", "audio", "evidence", "consistency", "arbiter", "validation")


def load(name):
    return json.loads((PACK / name).read_text(encoding="utf-8"))


def _policy_agent(claim, embedded, legacy):
    policy_id = intake.identifier(claim["policy"]["policy_id"] if legacy else claim["policy_id"])
    source = embedded if embedded is not None else claim["policy"] if legacy else next(
        (p for p in load("policies.json") if p["policy_id"] == policy_id), None)
    if not source or source["policy_id"] != policy_id:
        raise ValueError("unknown policy")
    cover = source["coverage"]
    if isinstance(cover, str) and legacy:
        collision = cover == "dommages collision"
    elif isinstance(cover, list) and all(isinstance(x, str) for x in cover):
        collision = "collision_damage" in cover
    else:
        raise ValueError("invalid coverage list")
    start, stop = source.get("effective_from"), source.get("effective_to")
    if not legacy or start is not None or stop is not None:
        start, stop = intake.iso_date(start), intake.iso_date(stop)
        if start > stop:
            raise ValueError("invalid policy period")
    amount = intake.money(source["deductible_eur"], allow_zero=True)
    return agents.ev("ev-form-policy", "form", policy_id, f"Police {policy_id} · franchise {amount} EUR.",
                     deductible_eur=amount, collision=collision, legacy_sample=legacy,
                     policy_id=policy_id, extraction_method="trusted_policy_registry",
                     **{"from": start, "to": stop})


def _link_quote(evidence, form, policy, trusted):
    q = evidence["attributes"]
    f = form["attributes"] if form else {}
    p = policy["attributes"] if policy else {}
    signals = []
    uncertain_anchor = any(x["field_name"] in {"claim_id", "vehicle_id", "policy_id", "incident_date"}
                           and q[x["field_name"]] is None for x in q["fields"])
    for k, expected in (("claim_id", f.get("claim_id")), ("vehicle_id", f.get("vehicle_id")),
                        ("policy_id", p.get("policy_id")), ("incident_date", f.get("date"))):
        if q.get(k) and expected and q[k].casefold() != expected.casefold():
            signals.append(f"{k}_mismatch")
    if f.get("type") == "mechanical_failure":
        signals.append("collision_quote_not_applicable")
    q["relevance_status"] = ("irrelevant" if signals else "relevant" if not uncertain_anchor and form and
                             (trusted or (q["claim_id"] is not None and q["claim_id"].casefold() == f["claim_id"].casefold())
                              or (q["vehicle_id"] and f.get("vehicle_id") and q["incident_date"] == f["date"]))
                             else "uncertain")
    q["relevance_reasons"] = signals or (["bundled_fixture_attachment"] if trusted else
                                        ["matching_declared_anchor"] if q["relevance_status"] == "relevant"
                                        else ["no_unambiguous_incident_link"])


def _integrity(records):
    images = [e for e in records if e["source_type"] == "image"]
    matches = []
    for i, right in enumerate(records):
        a = right["attributes"]
        if right["source_type"] not in {"pdf", "image", "audio"} or not a.get("content_hash"):
            continue
        for left in records[:i]:
            b = left["attributes"]
            if left["source_type"] != right["source_type"]:
                continue
            exact = a["content_hash"] == b.get("content_hash")
            near = a.get("dhash") and b.get("dhash") and (
                int(a["dhash"], 16) ^ int(b["dhash"], 16)).bit_count() <= 5
            if exact or near:
                matches.append({"kind": "sha256_exact" if exact else "dhash_near", "scope": "within_claim",
                                "evidence_ids": [left["evidence_id"], right["evidence_id"]],
                                "affects_fraud_score": False})
    return {"matches": matches, "image_count": len(images), "historical_search": "not_available"}


def run(claim, base=PACK, policy=None, *, contract=CONTRACT, progress=None):
    base = Path(base).resolve()
    fixture_scope = base in {PACK, SAMPLE}
    legacy = base == SAMPLE and isinstance(claim, dict) and "policy" in claim and "policy_id" not in claim
    errors, statuses = [], {}
    claim_id = "UNKNOWN"
    store = {"schema_version": "2026.2", "claim_id": claim_id, "domain": "auto", "evidences": [],
             "errors": errors, "fraud": {"score": 0.0, "signals": []},
             "consistency": {"status": "ambiguous", "issues": []}}
    records = store["evidences"]
    started = {}

    def mark(key, status):
        if status == "running":
            started[key] = time.perf_counter()
        row = {"status": status, "ms": round((time.perf_counter() - started[key]) * 1000, 2)
               if key in started and status != "running" else None}
        statuses[key] = row
        if progress:
            progress(key, row)

    for stage in STAGES:
        mark(stage, "pending")

    def add(row):
        row["attributes"]["owner_claim_id"] = claim_id
        records.append(row)

    form = pol = None
    mark("form", "running")
    try:
        if not isinstance(claim, dict) or claim.get("domain", "auto") != "auto":
            raise ValueError("unrecognized form or domain")
        claim_id = store["claim_id"] = intake.identifier(claim["claim_id"])
        form = agents.form_agent(claim, legacy)
        add(form)
        mark("form", "completed")
    except (KeyError, ValueError, TypeError):
        errors.append("invalid_input: form")
        mark("form", "failed")
    mark("policy", "running")
    try:
        if form is None:
            raise ValueError("no form")
        pol = _policy_agent(claim, policy, legacy)
        clauses = agents.contract_agent(Path(contract))
        if not clauses:
            raise ValueError("unreadable contract")
        add(pol)
        for clause in clauses:
            add(clause)
        mark("policy", "completed" if all(c["attributes"]["role"] for c in clauses) else "uncertain")
    except (KeyError, ValueError, TypeError, OSError):
        pol = None
        errors.append("invalid_input: policy")
        mark("policy", "failed")

    items = claim.get("attachments", []) if isinstance(claim, dict) else []
    if not isinstance(items, list) or len(items) > intake.MAX_ATTACHMENTS:
        items = []
        errors.append("invalid_input: attachment collection")
    tasks = []
    for n, item in enumerate(items, 1):
        name, purpose = (item.get("path"), item.get("type")) if isinstance(item, dict) else (item, None)
        try:
            path = intake.attachment(name, base, ASSETS if fixture_scope else ())
            trusted = fixture_scope and path in ASSETS
            suf = path.suffix.lower()
            if suf == ".svg" and not trusted:
                raise ValueError("only bundled SVG allowed")
            kind = ("documents" if suf in intake.DOCUMENT or (purpose in {"pdf", "document"} and suf in intake.IMAGE)
                    else "audio" if suf in intake.AUDIO else "images")
            tasks.append((n, path, trusted, kind))
        except (OSError, ValueError, TypeError):
            errors.append(f"invalid_input: attachment {n}")

    def specialist(task):
        n, path, trusted, kind = task
        digest = None

        def failed(reason):
            row = agents.ev(f"ev-failed-{n}", {"documents": "pdf", "images": "image", "audio": "audio"}[kind],
                            path.name, "Traitement impossible.", 0, validation_status="processing_failed",
                            relevance_status="uncertain", extraction_method="unavailable", content_hash=digest)
            return row, "failed", f"extraction_failed: {kind} attachment {n}{reason}"

        try:
            data, digest = intake.content(path)
            if kind == "documents":
                row = agents.estimate_agent(path, data, digest, n)
                _link_quote(row, form, pol, trusted)
                a = row["attributes"]
                status = "completed" if a["validation_status"] == "validated" else "uncertain"
                if not (a["fields"] or a["ocr_snippets"]):
                    a["validation_status"] = "processing_failed"
                    return row, "failed", f"extraction_failed: document {n} (no supported fields)"
                return row, status, None
            if kind == "audio":
                row = agents.audio_agent(path, n, data, digest)
                return row, "uncertain", None
            row = agents.image_agent(path, n, data, digest, trusted)
            return row, "completed" if trusted or row["attributes"].get("detections") else "uncertain", None
        except TimeoutError:
            return failed(" (timeout)")
        except (RuntimeError, ImportError):
            row, status, _ = failed("")
            return row, status, f"low_quality: {kind} attachment {n} (model/decoder unavailable)"
        except Exception:
            return failed("")

    seen = defaultdict(list)
    pending = Counter(t[3] for t in tasks)
    for kind in ("documents", "images", "audio"):
        mark(kind, "running" if pending[kind] else "skipped")
    outcomes = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(specialist, task): task for task in tasks}
        for future in as_completed(futures):
            n, _, _, kind = futures[future]
            row, status, error = outcomes[n] = future.result()
            seen[kind].append(status)
            pending[kind] -= 1
            if not pending[kind]:
                states = seen[kind]
                mark(kind, "failed" if all(x == "failed" for x in states) else
                     "completed" if all(x == "completed" for x in states) else "uncertain")
    # Completion order changes telemetry only, never evidence order or core decisions.
    for n in sorted(outcomes):
        row, _, error = outcomes[n]
        if row:
            add(row)
        if error:
            errors.append(error)

    mark("evidence", "running")
    problems = schema.validate_store(store)
    if problems:
        errors.append("invalid_evidence_store")
        # Invalid store is never handed to the arbiter.
        mark("evidence", "failed")
        for key in ("consistency", "arbiter", "validation"):
            mark(key, "skipped")
        return {**store, "stages": statuses}, arbiter.abstention(store, errors)
    store["integrity"] = _integrity(records)
    mark("evidence", "completed")
    mark("consistency", "running")
    arbiter.analyse(store)
    mark("consistency", "completed")
    mark("arbiter", "running")
    decision = arbiter.arbitrate(store)
    mark("arbiter", "completed")
    mark("validation", "running")
    reasons = arbiter.validate(decision, store)
    if reasons:
        errors.append("citation_invalid: " + ",".join(reasons))
        decision = arbiter.abstention(store, errors)
    mark("validation", "failed" if reasons else "completed")
    return {**store, "stages": statuses}, decision


def letter(d):
    result = {"covered": f"est pris en charge à hauteur de {d['eligible_amount_eur']:.2f} EUR"
              if d["eligible_amount_eur"] is not None else "nécessite vérification",
              "not_covered": "n’est pas couvert par la garantie applicable",
              "undetermined": "nécessite un examen par un gestionnaire"}[d["decision"]]
    return f"PROJET — Madame, Monsieur, votre dossier {d['claim_id']} {result}."
