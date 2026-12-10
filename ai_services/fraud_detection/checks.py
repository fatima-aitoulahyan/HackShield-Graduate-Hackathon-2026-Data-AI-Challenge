from __future__ import annotations

import unicodedata
from datetime import date

WEIGHTS = {
    "DATE_MISMATCH": 30,
    "POLICY_NUMBER_MISMATCH": 30,
    "DAMAGE_ZONE_MISMATCH": 30,
    "NO_DAMAGE_DETECTED": 25,
    "DOCUMENT_CONFLICT": 25,
    "LOCATION_MISMATCH": 15,
    "LATE_DECLARATION": 10,
    "DOCUMENT_DATE_ANOMALY": 10,
}
HIGH_THRESHOLD = 60
MEDIUM_THRESHOLD = 30
LATE_DECLARATION_DAYS = 30
TYPES_WITHOUT_VISIBLE_DAMAGE = {"theft"}


def _norm(text) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return " ".join(text.lower().replace("-", " ").split())


def _same_place(a, b) -> bool:
    a, b = _norm(a), _norm(b)
    return bool(a and b) and (a == b or a in b or b in a)


def _iso(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def _indicator(code, description, **evidence):
    return {"type": code, "weight": WEIGHTS[code], "description": description, "evidence": evidence}


def detect_fraud(claim: dict, document_analysis: dict, damage_analysis: dict, submitted_on=None) -> dict:
    """
    claim:             {accident_date, location, policy_number, ...} saisis dans l'application
    document_analysis: sortie fusionnée du service documents ({"available", "data", "per_document"})
    damage_analysis:   sortie de vehicle_damage.analyze_images (+ "available")
    """
    indicators, performed, skipped = [], [], []
    data = (document_analysis or {}).get("data") or {}
    docs_ok = bool((document_analysis or {}).get("available"))

    # 1. Date : application vs documents
    claim_date, doc_date = _iso(claim.get("accident_date")), _iso(data.get("accident_date"))
    if claim_date and doc_date:
        performed.append("date")
        if claim_date != doc_date:
            indicators.append(_indicator("DATE_MISMATCH",
                              "La date saisie diffère de celle du document.",
                              claimed=str(claim_date), document=str(doc_date)))
    else:
        skipped.append("date")

    # 2. Lieu
    if claim.get("location") and data.get("location"):
        performed.append("location")
        if not _same_place(claim["location"], data["location"]):
            indicators.append(_indicator("LOCATION_MISMATCH",
                              "Le lieu saisi diffère de celui du document.",
                              claimed=claim["location"], document=data["location"]))
    else:
        skipped.append("location")

    # 3. N° de police
    if claim.get("policy_number") and data.get("policy_number"):
        performed.append("policy_number")
        if _norm(claim["policy_number"]).replace(" ", "") != _norm(data["policy_number"]).replace(" ", ""):
            indicators.append(_indicator("POLICY_NUMBER_MISMATCH",
                              "Le numéro de police saisi diffère de celui du document.",
                              claimed=claim["policy_number"], document=data["policy_number"]))
    else:
        skipped.append("policy_number")

    # 4. Documents entre eux
    conflicts = _document_conflicts((document_analysis or {}).get("per_document") or [])
    if conflicts:
        performed.append("document_consistency")
        indicators.append(_indicator("DOCUMENT_CONFLICT",
                          "Des documents du dossier se contredisent.", conflicts=conflicts))
    elif len((document_analysis or {}).get("per_document") or []) > 1:
        performed.append("document_consistency")
    else:
        skipped.append("document_consistency")

    # 5. Anomalies de date relevées par le validateur de documents
    anomalies = [w for w in (document_analysis or {}).get("warnings", []) if str(w).startswith("accident_date_")]
    if anomalies:
        indicators.append(_indicator("DOCUMENT_DATE_ANOMALY", "Date du document invraisemblable.", warnings=anomalies))

    # 6. Déclaration tardive
    submitted = submitted_on if isinstance(submitted_on, date) else _iso(submitted_on)
    if claim_date and submitted:
        performed.append("declaration_delay")
        delay = (submitted - claim_date).days
        if delay > LATE_DECLARATION_DAYS:
            indicators.append(_indicator("LATE_DECLARATION",
                              f"Sinistre déclaré {delay} jours après l'accident.", delay_days=delay))
    else:
        skipped.append("declaration_delay")

    # 7. Dégâts déclarés vs détectés
    accident_type = data.get("accident_type")
    damage_ok = bool((damage_analysis or {}).get("available"))
    if damage_ok and docs_ok and accident_type not in TYPES_WITHOUT_VISIBLE_DAMAGE and data.get("declared_damage"):
        performed.append("damage_visible")
        if not damage_analysis.get("damage_detected"):
            indicators.append(_indicator("NO_DAMAGE_DETECTED",
                              "Des dégâts sont déclarés mais aucun n'est détecté sur les photos.",
                              declared=data.get("declared_damages") or [data["declared_damage"]]))
    else:
        skipped.append("damage_visible")

    declared_zones = set(data.get("declared_damages") or ([data["declared_damage"]] if data.get("declared_damage") else []))
    detected_parts = set((damage_analysis or {}).get("vehicle_parts") or [])
    if damage_ok and declared_zones and detected_parts:
        performed.append("damage_zone")
        if not declared_zones & detected_parts:
            indicators.append(_indicator("DAMAGE_ZONE_MISMATCH",
                              "La zone endommagée déclarée ne correspond à aucune zone détectée.",
                              declared=sorted(declared_zones), detected=sorted(detected_parts)))
    else:
        # modèle VehiDE : pas de partie du véhicule -> comparaison impossible (≠ cohérent)
        skipped.append("damage_zone")

    score = min(sum(i["weight"] for i in indicators), 100)
    risk = "HIGH" if score >= HIGH_THRESHOLD else "MEDIUM" if score >= MEDIUM_THRESHOLD else "LOW"
    return {
        "fraud_score": score,
        "risk_level": risk,
        "indicators": indicators,
        "checks_performed": performed,
        "checks_skipped": skipped,
        "disclaimer": "Score de risque indicatif, ne constitue pas une preuve de fraude.",
    }


def _document_conflicts(per_document):
    conflicts = []
    for field in ("accident_date", "accident_type", "policy_number"):
        values = {}
        for doc in per_document:
            value = (doc.get("data") or {}).get(field)
            if value:
                values.setdefault(str(value), []).append(doc.get("id"))
        if len(values) > 1:
            conflicts.append({"field": field, "values": values})
    return conflicts
