"""python run.py : cas officiels, perturbations, metriques, rapport HTML."""
import argparse, copy, html, json, math, platform, statistics, time
from pathlib import Path
from vericlaim import arbiter, intake, schema
from vericlaim.pipeline import DATA, load, letter, run

OUT = Path(__file__).parent / "results" / "verified"

FRAUD = {"CLM-SYN-003", "devis anterieur + montant"}  # cas attendus en revue fraude

def scenarios():
    c = {x["claim_id"][-3:]: x for x in load("claims.json")}
    exp = {x["claim_id"]: (x["coverage_decision"], x["route"]) for x in load("expected-results.json")}
    for x in c.values():
        yield "officiel", x["claim_id"], x, exp[x["claim_id"]]
    review, fraud = ("undetermined", "human_review"), ("undetermined", "fraud_review")
    for name, path, value, want in [
        ("piece absente", ("attachments",), ["absent.svg", "../sample-claim/repair-estimate.txt"], review),
        ("sans photo", ("attachments",), ["../sample-claim/repair-estimate.txt"], review),
        ("date invalide", ("incident", "date"), "2026-13-45", review),
        ("police inconnue", ("policy_id",), "POL-X", review),
        ("montant x5", ("estimated_amount_eur",), 9000, review),
        ("devis anterieur + montant", ("incident", "date"), "2026-11-25", review),
        ("type non supporte", ("attachments",), ["claims.json"], review)]:
        x = copy.deepcopy(c["001"])
        target = x
        for k in path[:-1]:
            target = target[k]
        target[path[-1]] = value
        if name == "devis anterieur + montant":
            x["estimated_amount_eur"], want = 9000, fraud
        yield "perturbation", name, x, want

def main(output=None):
    output = Path(output or OUT)
    output.mkdir(parents=True, exist_ok=True)
    (output / "stores").mkdir(exist_ok=True)
    rows, times, bad_schema, bad_cites = [], [], [], []
    for kind, name, claim, want in scenarios():
        t = time.perf_counter()
        store, d = run(claim)
        times.append((time.perf_counter() - t) * 1000)
        ok = (d["decision"], d["route"]) == want
        rows.append((kind, name, ok, d, store))
        bad_schema.extend(schema.validate_store(store))
        bad_cites.extend(arbiter.validate(d, store))
        (output / "stores" / (name.replace(" ", "_").replace("+", "") + ".json")).write_text(json.dumps(store, indent=2), encoding="utf-8")
        print(f"{'OK ' if ok else 'ERR'} {name:28} {d['decision']:13} {d['route']:13} {d['fraud_score']}")
    score = lambda k: f"{sum(r[2] for r in rows if r[0] == k)}/{sum(r[0] == k for r in rows)}"
    n = len(rows)
    auto = [r for r in rows if r[3]["route"] == "automatic"]
    tp = sum(r[3]["route"] == "fraud_review" and r[1] in FRAUD for r in rows)
    fp = sum(r[3]["route"] == "fraud_review" and r[1] not in FRAUD for r in rows)
    fn = sum(r[3]["route"] != "fraud_review" and r[1] in FRAUD for r in rows)
    errs = [e.split(":")[0] for r in rows for e in r[3]["errors"]]
    metrics = {"protocol": "4 public official cases + 7 development perturbations, no neural inference",
               "python": platform.python_version(), "os": platform.platform(),
               "routage_exact": f"{sum(r[2] for r in rows)}/{n}",
               "routing_accuracy": sum(r[3]["route"] == expected[1] for r, (*_, expected) in zip(rows, scenarios())) / n,
               "decision_accuracy": sum(r[3]["decision"] == expected[0] for r, (*_, expected) in zip(rows, scenarios())) / n,
               "precision_automatique": f"{sum(r[2] for r in auto)}/{len(auto)}",
               "incorrect_automatic_payments": sum(not r[2] for r in auto if r[3]["decision"] == "covered"),
               "automatic_payment_recommendations": sum(r[3]["decision"] == "covered" for r in auto),
               "automatic_payment_amount_checked": rows[0][3]["eligible_amount_eur"] == 1550,
               "taux_revue_humaine": round(1 - len(auto) / n, 2),
               "fraud_review_proxy_tp_fp_fn": [tp, fp, fn],
               "scores_fraude_evalues": sorted(r[3]["fraud_score"] for r in rows if r[3]["fraud_assessment"] == "assessed"),
               "echecs_par_type": {k: errs.count(k) for k in sorted(set(errs))},
               "latence_p50_ms": round(statistics.median(times), 1),
               "latence_p95_ms": round(sorted(times)[math.ceil(.95 * n) - 1], 1),
               "officiels": score("officiel"), "perturbations": score("perturbation"),
               "stores_conformes_au_schema": f"{len(rows)}/{len(rows)}" if not bad_schema else bad_schema,
               "citations_invalides": len(bad_cites), "latence_moyenne_ms": round(statistics.mean(times), 1),
               "latence_max_ms": round(max(times), 1), "cout_api_eur_mode_local": 0}
    print(metrics)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (output / "example-decision.json").write_text(json.dumps(rows[0][3], indent=2), encoding="utf-8")
    e = lambda v: html.escape(str(v))
    cards = "".join(
        f"<details class={d['route']}><summary><b>{e(n)}</b> : {d['decision']} / {d['route']} / risque {d['fraud_risk']}</summary>"
        f"<p>{e(d['explanation'])}</p><p>Citations : {e(', '.join(d['citations']))}</p>"
        f"<p>Signaux : {e(d['fraud_signals'])} | Erreurs : {e(d['errors'])}</p><p><i>{e(letter(d))}</i></p><ul>"
        + "".join(f"<li><code>{x['evidence_id']}</code> {e(x['claim'])}</li>" for x in s["evidences"])
        + "</ul></details>" for _, n, _, d, s in rows)
    (output / "report.html").write_text(
        "<!doctype html><meta charset=utf-8><title>VeriClaim</title><style>body{font:16px system-ui;max-width:850px;margin:30px auto;padding:0 12px}"
        "details{border-left:6px solid #d98c00;background:#f5f5f5;padding:10px;margin:8px}.automatic{border-color:#17803d}"
        f".fraud_review{{border-color:#b42318}}</style><h1>VeriClaim - portail de revue</h1><p>{e(metrics)}</p>{cards}", encoding="utf-8")
    return all(r[2] for r in rows) and not bad_schema and not bad_cites and metrics["automatic_payment_amount_checked"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim-dir", type=Path, help="Dossier avec claim.json et attachments relatifs.")
    parser.add_argument("--out", type=Path, help="Répertoire du benchmark, ou fichier JSON pour --claim-dir.")
    args = parser.parse_args()
    if args.claim_dir:
        try:
            source = args.claim_dir / "claim.json"
            if source.stat().st_size > 128_000:
                raise ValueError("form too large")
            claim = intake.parse_json(source.read_text(encoding="utf-8-sig"))
            store, decision = run(claim, args.claim_dir)
            payload = json.dumps({"store": store, "decision": decision, "letter": letter(decision)},
                                 ensure_ascii=True, allow_nan=False, indent=2)
        except (OSError, ValueError, RecursionError) as exc:
            parser.error(f"claim.json invalide ({type(exc).__name__})")
        if args.out:
            args.out.write_text(payload, encoding="utf-8")
        else:
            print(payload)
    else:
        raise SystemExit(0 if main(args.out) else 1)
