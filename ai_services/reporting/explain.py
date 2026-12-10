"""Transforme les résultats structurés en phrases lisibles (fr / en)."""
from __future__ import annotations

import os

MSG = {
    "fr": {
        "DOCUMENTS_UNAVAILABLE": "Aucun document n'a pu être analysé.",
        "DOCUMENTS_INCOMPLETE": "Informations manquantes dans les documents : {missing}.",
        "DAMAGE_UNAVAILABLE": "L'analyse des photos n'a pas pu être réalisée.",
        "NO_DAMAGE_DETECTED": "Aucun dégât n'est détecté sur les photos.",
        "LOW_CONFIDENCE_DETECTION": "Détection de dégâts peu fiable (confiance max {confidence}).",
        "POLICY_UNAVAILABLE": "Analyse du contrat indisponible : {reason}",
        "POLICY_NEEDS_REVIEW": "Analyse du contrat non concluante : {reason}",
        "FRAUD_UNAVAILABLE": "Le contrôle d'incohérences n'a pas pu être réalisé.",
        "FRAUD_HIGH": "Risque d'incohérences élevé (score {score}/100) : examen humain requis.",
        "FRAUD_MEDIUM_NOTED": "Risque d'incohérences moyen (score {score}/100), à surveiller.",
        "COVERED_BY_POLICY": "Le sinistre est couvert par le contrat.",
        "NOT_COVERED_BY_POLICY": "Le sinistre n'est pas couvert par le contrat.",
        "clause_coverage": "Garantie : clause {clause} (page {page}) – {reason}",
        "clause_exclusion": "Exclusion : clause {clause} (page {page}) – {reason}",
        "clause_deductible": "Franchise : clause {clause} (page {page}), {amount} {currency}",
        "clause_limit": "Plafond : clause {clause} (page {page}), {amount} {currency}",
        "clause_condition": "Condition : clause {clause} (page {page}) – {reason}",
        "damage_found": "Dégâts détectés sur les photos : {classes} ({count} détection(s)).",
        "no_inconsistency": "Aucune incohérence détectée entre la déclaration, les documents et les photos.",
        "skipped": "Contrôles non réalisables (données absentes) : {skipped}.",
        "decision_label": {"COVERED": "Couvert", "NOT_COVERED": "Non couvert", "HUMAN_REVIEW": "Examen humain"},
    },
    "en": {
        "DOCUMENTS_UNAVAILABLE": "No document could be analysed.",
        "DOCUMENTS_INCOMPLETE": "Missing information in documents: {missing}.",
        "DAMAGE_UNAVAILABLE": "Photo analysis could not be performed.",
        "NO_DAMAGE_DETECTED": "No damage detected on the photos.",
        "LOW_CONFIDENCE_DETECTION": "Low-confidence damage detection (max confidence {confidence}).",
        "POLICY_UNAVAILABLE": "Policy analysis unavailable: {reason}",
        "POLICY_NEEDS_REVIEW": "Policy analysis inconclusive: {reason}",
        "FRAUD_UNAVAILABLE": "Inconsistency check could not be performed.",
        "FRAUD_HIGH": "High inconsistency risk (score {score}/100): human review required.",
        "FRAUD_MEDIUM_NOTED": "Medium inconsistency risk (score {score}/100), to monitor.",
        "COVERED_BY_POLICY": "The claim is covered by the policy.",
        "NOT_COVERED_BY_POLICY": "The claim is not covered by the policy.",
        "clause_coverage": "Coverage: clause {clause} (page {page}) – {reason}",
        "clause_exclusion": "Exclusion: clause {clause} (page {page}) – {reason}",
        "clause_deductible": "Deductible: clause {clause} (page {page}), {amount} {currency}",
        "clause_limit": "Limit: clause {clause} (page {page}), {amount} {currency}",
        "clause_condition": "Condition: clause {clause} (page {page}) – {reason}",
        "damage_found": "Damage detected on photos: {classes} ({count} detection(s)).",
        "no_inconsistency": "No inconsistency found between declaration, documents and photos.",
        "skipped": "Checks not possible (missing data): {skipped}.",
        "decision_label": {"COVERED": "Covered", "NOT_COVERED": "Not covered", "HUMAN_REVIEW": "Human review"},
    },
}


def default_lang() -> str:
    lang = os.getenv("HACKSHIELD_REPORT_LANG", "fr")
    return lang if lang in MSG else "fr"


def _fmt(template, **kw):
    class _Safe(dict):
        def __missing__(self, key):
            return "?"
    return template.format_map(_Safe(kw))


def reason_text(reason: dict, lang: str) -> str:
    params = dict(reason.get("params") or {})
    for key, value in list(params.items()):
        if isinstance(value, (list, tuple)):
            params[key] = ", ".join(map(str, value))
        elif value is None:
            params[key] = "n/a"
    return _fmt(MSG[lang][reason["code"]], **params)


def decision_label(decision: str, lang: str | None = None) -> str:
    lang = lang or default_lang()
    return MSG[lang]["decision_label"].get(decision, decision)


def build_explanation(decision_details: dict, damage: dict, policy: dict, fraud: dict, lang: str | None = None) -> list[str]:
    lang = lang or default_lang()
    m = MSG[lang]
    lines = [reason_text(r, lang) for r in decision_details.get("reasons", [])]

    for c in (policy or {}).get("applicable_clauses", []):
        key = f"clause_{c.get('type')}"
        if key in m:
            lines.append(_fmt(m[key], clause=c.get("clause", "?"), page=c.get("page", "?"),
                              reason=c.get("reason", ""), amount=c.get("amount", ""), currency=c.get("currency", "")))

    if (damage or {}).get("damage_detected"):
        lines.append(_fmt(m["damage_found"], classes=", ".join(damage.get("classes", [])), count=damage.get("detection_count", 0)))

    if fraud:
        if fraud.get("indicators"):
            lines.extend(i["description"] for i in fraud["indicators"])
        elif not fraud.get("checks_performed"):
            pass
        else:
            lines.append(m["no_inconsistency"])
        if fraud.get("checks_skipped"):
            lines.append(_fmt(m["skipped"], skipped=", ".join(fraud["checks_skipped"])))
    return lines
