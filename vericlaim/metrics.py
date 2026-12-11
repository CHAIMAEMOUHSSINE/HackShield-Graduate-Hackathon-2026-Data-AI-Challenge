"""Evaluation metrics over routing labels (not real fraud labels)."""
import math
from collections import Counter

ROUTES = ("automatic", "human_review", "fraud_review")


def rate(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def routing(expected, actual):
    if len(expected) != len(actual) or any(x not in ROUTES for x in (*expected, *actual)):
        raise ValueError("route arrays must match and use official labels")
    pairs = Counter(zip(expected, actual))
    scores = {}
    for name in ROUTES:
        tp = pairs[name, name]
        fp = sum(pairs[x, name] for x in ROUTES if x != name)
        fn = sum(pairs[name, x] for x in ROUTES if x != name)
        scores[name] = {"precision": rate(tp, tp + fp), "recall": rate(tp, tp + fn),
                        "f1": rate(2 * tp, 2 * tp + fp + fn), "support": tp + fn}
    return {"count": len(expected), "accuracy": rate(sum(pairs[x, x] for x in ROUTES), len(expected)),
            "review_rate": rate(sum(x != "automatic" for x in actual), len(actual)),
            "expected_rows_predicted_columns": {x: {y: pairs[x, y] for y in ROUTES} for x in ROUTES},
            "classes": scores}


def latency(samples):
    if not samples:
        return {"count": 0, "mean_ms": None, "p95_ms_nearest_rank": None}
    samples = sorted(samples)
    if not all(math.isfinite(x) and x >= 0 for x in samples):
        raise ValueError("latency must be a finite nonnegative number")
    return {"count": len(samples), "mean_ms": round(sum(samples) / len(samples), 3),
            "p95_ms_nearest_rank": round(samples[math.ceil(.95 * len(samples)) - 1], 3)}
