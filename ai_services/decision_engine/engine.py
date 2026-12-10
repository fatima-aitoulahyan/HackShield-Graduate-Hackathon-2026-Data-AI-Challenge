from __future__ import annotations

COVERED = "COVERED"
NOT_COVERED = "NOT_COVERED"
HUMAN_REVIEW = "HUMAN_REVIEW"

LOW_CONFIDENCE = 0.40  # en dessous, la meilleure détection est jugée trop incertaine
TYPES_WITHOUT_VISIBLE_DAMAGE = {"theft"}


def _r(code, **params):
    return {"code": code, "params": params}


def make_decision(documents: dict, damage: dict, policy: dict, fraud: dict) -> dict:
    """Retourne {"decision", "reasons": [{code, params}], "review_reasons": [...]}."""
    review = []
    data = (documents or {}).get("data") or {}

    # --- documents
    if not (documents or {}).get("available"):
        review.append(_r("DOCUMENTS_UNAVAILABLE"))
    elif (documents or {}).get("missing_fields"):
        review.append(_r("DOCUMENTS_INCOMPLETE", missing=documents["missing_fields"]))

    # --- photos
    if not (damage or {}).get("available"):
        review.append(_r("DAMAGE_UNAVAILABLE"))
    else:
        if not damage.get("damage_detected") and data.get("accident_type") not in TYPES_WITHOUT_VISIBLE_DAMAGE:
            review.append(_r("NO_DAMAGE_DETECTED"))
        conf = damage.get("max_confidence")
        if damage.get("damage_detected") and conf is not None and conf < LOW_CONFIDENCE:
            review.append(_r("LOW_CONFIDENCE_DETECTION", confidence=conf))

    # --- contrat
    coverage = (policy or {}).get("coverage")
    if not (policy or {}).get("available"):
        review.append(_r("POLICY_UNAVAILABLE", reason=(policy or {}).get("review_reason")))
    elif coverage not in ("covered", "not_covered"):
        review.append(_r("POLICY_NEEDS_REVIEW", reason=policy.get("review_reason")))

    # --- fraude
    risk = (fraud or {}).get("risk_level")
    if risk is None:
        review.append(_r("FRAUD_UNAVAILABLE"))
    elif risk == "HIGH":
        review.append(_r("FRAUD_HIGH", score=fraud.get("fraud_score")))

    if review:
        return {"decision": HUMAN_REVIEW, "reasons": review, "review_reasons": review}

    reasons = []
    if risk == "MEDIUM":
        reasons.append(_r("FRAUD_MEDIUM_NOTED", score=fraud.get("fraud_score")))
    if coverage == "covered":
        reasons.append(_r("COVERED_BY_POLICY"))
        return {"decision": COVERED, "reasons": reasons, "review_reasons": []}
    reasons.append(_r("NOT_COVERED_BY_POLICY"))
    return {"decision": NOT_COVERED, "reasons": reasons, "review_reasons": []}
