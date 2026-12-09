"""Lexical retrieval is separate from the supported contract interpretation."""
import hashlib
import math
import re
from collections import Counter

QUERIES = {
    "collision": "collision damage covered effective dates consistent event",
    "exclusion": "mechanical failure without insured collision excluded",
    "completeness": "claimant evidence missing human review damage",
    "fraud": "material contradictions repair estimate fraud review",
    "deductible": "deductible eligible repair amount subtracted policy",
}
# Reviewed semantic allowlist for the supplied policy language, not its clause IDs.
# Unknown wording never inherits a payment rule from retrieval similarity.
SUPPORTED = {
    "collision": "Collision damage is covered when the incident occurs between the policy effective dates and the reported damage is consistent with the declared event.",
    "exclusion": "Mechanical failure without an insured collision is excluded from `collision_damage` coverage.",
    "completeness": "The claimant must provide a description of the incident and reasonable evidence of the damage. Missing evidence does not prove fraud; it requires human review.",
    "fraud": "Material contradictions between the declared date, the damage description, the repair estimate and available history require a fraud review. A fraud signal is not, by itself, proof of fraud.",
    "deductible": "When a covered claim is accepted, the deductible stated in the policy is subtracted from the eligible repair amount.",
}


def clause_role(text):
    normalized = " ".join(text.split())
    return next((role for role, clause in SUPPORTED.items() if clause == normalized), None)


def retrieve(text):
    """BM25 over all supplied sections; preserve exact bodies and audited roles."""
    rows = re.findall(r"^## Clause ([A-Za-z0-9][A-Za-z0-9-]{0,63}) - ([^\n]+)\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    tokens = lambda value: re.findall(r"[^\W_]+", value.casefold())
    docs = [Counter(tokens(title + " " + body)) for _, title, body in rows]
    avg = sum(sum(d.values()) for d in docs) / max(len(docs), 1) or 1
    version = hashlib.sha256(text.encode()).hexdigest()
    for (cid, title, body), doc in zip(rows, docs):
        scores = {}
        for role, query in QUERIES.items():
            total = 0
            for token in sorted(set(tokens(query))):
                freq = doc[token]
                df = sum(token in d for d in docs)
                total += math.log1p((len(docs) - df + .5) / (df + .5)) * (
                    freq * 2.2 / (freq + 1.2 * (.25 + .75 * sum(doc.values()) / avg)))
            scores[role] = round(total, 6)
        yield cid, title, body.strip(), clause_role(body), scores, version
