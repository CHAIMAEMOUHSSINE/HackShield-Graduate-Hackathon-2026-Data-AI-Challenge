"""Small paired, development-only ablation. No inference or data tuning."""
import copy
import json
from pathlib import Path

from run import scenarios
from vericlaim import arbiter
from vericlaim.pipeline import run


if __name__ == "__main__":
    corpus = [(name, run(claim)[0], want) for _, name, claim, want in scenarios()]
    results = {}
    for method, gate in (("bounded", True), ("additive", True), ("bounded", False)):
        rows = []
        for name, store, want in corpus:
            d = arbiter.arbitrate(copy.deepcopy(store), aggregate=method, relevance=gate)
            rows.append({"case": name, "expected": list(want), "route": d["route"], "decision": d["decision"],
                         "score": d["fraud_score"], "signals": d["fraud_signals"]})
        results[f"{method}/relevance-{gate}"] = {
            "exact_pairs": sum([r["decision"], r["route"]] == r["expected"] for r in rows),
            "improper_automatic_payments": sum(r["decision"] == "covered" and r["route"] == "automatic"
                                              and r["expected"] != ["covered", "automatic"] for r in rows),
            "review_count": sum(r["route"] != "automatic" for r in rows), "rows": rows}
    output = Path("results/verified/ablation.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for label, data in results.items():
        print(label, {name: value for name, value in data.items() if name != "rows"})
