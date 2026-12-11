"""Release check and repeatable, labeled evaluation of the supplied synthetic scenarios."""
import argparse
import json
import platform
import time
from collections import Counter
from pathlib import Path

from run import scenarios
from vericlaim import arbiter, schema
from vericlaim.metrics import latency, rate, routing
from vericlaim.pipeline import load, run


def evaluate():
    official = {case["claim_id"]: case for case in load("expected-results.json")}
    cases = []
    for subset, name, claim, (expected_decision, expected_route) in scenarios():
        start = time.perf_counter()
        store, decision = run(claim)
        elapsed = (time.perf_counter() - start) * 1000
        expected = official.get(name, {})
        issues = schema.validate_store(store)
        unsupported = arbiter.validate(decision, store)
        required = expected.get("required_citations", [])
        missing = sorted(set(required) - set(decision["citations"]))
        correct = (decision["decision"], decision["route"]) == (expected_decision, expected_route)
        if expected and decision["fraud_risk"] != expected["fraud_risk"]:
            correct = False
        if name == "CLM-SYN-001" and decision["eligible_amount_eur"] != 1550:
            correct = False
        cases.append({"subset": subset, "case": name, "expected_decision": expected_decision,
                      "actual_decision": decision["decision"], "expected_route": expected_route,
                      "actual_route": decision["route"], "correct_case": correct and not (issues or unsupported or missing),
                      "required_citations": required, "missing_required_citations": missing,
                      "citations": decision["citations"], "schema_errors": issues,
                      "output_validation_errors": unsupported, "errors": decision["errors"],
                      "score_0_to_1": decision["fraud_score"] if decision["fraud_assessment"] == "assessed" else None,
                      "score_assessment": decision["fraud_assessment"],
                      "amount_eur": decision["eligible_amount_eur"], "latency_ms": round(elapsed, 4),
                      "agent_statuses": {k: row["status"] for k, row in store["stages"].items()}})
    return summarize(cases)


def summarize(cases):
    groups = {}
    for name in ("officiel", "perturbation"):
        selected = [c for c in cases if c["subset"] == name]
        groups[name] = {"passed": sum(x["correct_case"] for x in selected), "count": len(selected),
                        "coverage_accuracy": rate(sum(x["actual_decision"] == x["expected_decision"]
                                                      for x in selected), len(selected)),
                        "routing": routing([x["expected_route"] for x in selected],
                                           [x["actual_route"] for x in selected]),
                        "latency": latency([x["latency_ms"] for x in selected])}
    autos = [c for c in cases if c["actual_route"] == "automatic" and c["actual_decision"] == "covered"]
    agents = {name: dict(sorted(Counter(c["agent_statuses"][name] for c in cases).items()))
              for name in cases[0]["agent_statuses"]} if cases else {}
    return {"environment": {"python": platform.python_version(), "os": platform.platform(),
                            "engine": "local synthetic rules only; no model inference"},
            "scope": "Official visible regression plus authored perturbations; not an independent holdout",
            "groups": groups,
            "safety": {"schema_failures": sum(bool(c["schema_errors"]) for c in cases),
                       "decision_validation_failures": sum(bool(c["output_validation_errors"]) for c in cases),
                       "missing_official_citations": sum(len(c["missing_required_citations"]) for c in cases),
                       "automatic_payment_recommendations": len(autos),
                       "incorrect_automatic_payment_recommendations": sum(not c["correct_case"] for c in autos)},
            "agent_statuses": agents, "cases": cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, help="Write JSON to this file")
    args = p.parse_args()
    report = evaluate()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"scope": report["scope"], "groups": report["groups"], "safety": report["safety"]},
                     ensure_ascii=True, indent=2))
    return int(any(not case["correct_case"] for case in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
