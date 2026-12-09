"""Evaluate a frozen external synthetic holdout without using labels during analysis."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from vericlaim import arbiter, intake, schema
from vericlaim.pipeline import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON array: directory, decision, route, eligible_amount_eur")
    parser.add_argument("output", type=Path, help="New JSON path; never overwrites a first run")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output already exists; choose another versioned path")
    raw = args.manifest.read_bytes()
    entries = intake.parse_json(raw)
    if not isinstance(entries, list) or not entries:
        parser.error("nonempty array required")
    rows, ids, directories = [], set(), set()
    for entry in entries:
        dirname = intake.identifier(entry["directory"])
        directory = (args.manifest.resolve().parent / dirname).resolve()
        if directory.parent != args.manifest.resolve().parent or directory in directories:
            parser.error("claim directory escapes manifest scope or is repeated")
        directories.add(directory)
        source = (directory / "claim.json").read_bytes()
        if len(source) > 128_000:
            parser.error("claim form too large")
        claim = intake.parse_json(source)
        key = intake.identifier(claim["claim_id"])
        if key in ids:
            parser.error("repeated claim identifier")
        ids.add(key)
        expected = [entry["decision"], entry["route"], entry["eligible_amount_eur"]]
        if expected[0] not in {"covered", "not_covered", "undetermined"} or expected[1] not in {
            "automatic", "human_review", "fraud_review"
        }:
            parser.error("unknown expected decision/route")
        if expected[2] is not None:
            expected[2] = intake.money(expected[2], allow_zero=True)
        if expected[:2] == ["covered", "automatic"] and expected[2] is None:
            parser.error("automatic payment needs expected amount")
        store, d = run(claim, directory)
        actual = [d["decision"], d["route"], d["compensation"]["final"] if d["compensation"] else None]
        rows.append({"case": key, "form_sha256": hashlib.sha256(source).hexdigest(),
                     "attachments_sha256": [r["attributes"]["content_hash"] for r in store["evidences"]
                                            if r["source_type"] in {"pdf", "image", "audio"} and
                                            r["attributes"].get("content_hash")],
                     "expected": expected, "actual": actual, "schema_errors": schema.validate_store(store),
                     "output_validation_errors": arbiter.validate(d, store), "processing_errors": d["errors"]})
    size = len(rows)
    auto_pay = [r for r in rows if r["actual"][:2] == ["covered", "automatic"]]
    matrix = Counter(f"{r['expected'][1]} -> {r['actual'][1]}" for r in rows)
    report = {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "count": size,
              "coverage_accuracy": sum(r["expected"][0] == r["actual"][0] for r in rows) / size,
              "routing_accuracy": sum(r["expected"][1] == r["actual"][1] for r in rows) / size,
              "route_confusion_counts": dict(sorted(matrix.items())),
              "wrong_automatic_payments": sum(r["expected"] != r["actual"] for r in auto_pay),
              "automatic_payment_count": len(auto_pay),
              "review_count": sum(r["actual"][1] != "automatic" for r in rows),
              "unnecessary_manual_review_count": sum(r["expected"][1] == "automatic" and r["actual"][1] != "automatic" for r in rows),
              "note": "A hash identifies this manifest; independence and label quality require separate verification.",
              "rows": rows}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"Evaluated {size} claims; wrote {args.output}")


if __name__ == "__main__":
    main()
