"""Orchestrateur : appelle les services IA dans le bon ordre et fait circuler leurs résultats.

    Documents ──┐
                ├─► Policy (déclaration issue des documents + photos)
    Photos ─────┘            │
                             ▼
              Fraud (documents + photos + saisie)  ──►  Decision  ──►  Explication

Aucun import Django ici : le pipeline reçoit des dicts et rend un dict, donc il se
teste sans base de données. Chaque étape est isolée : une erreur dans un service
est consignée et mène à HUMAN_REVIEW, elle ne fait jamais planter tout le dossier.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .decision_engine import make_decision
from .fraud_detection import detect_fraud
from .reporting import build_explanation

try:  # charge projet/.env (GEMINI_API_KEY...) pour tous les services
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:  # pragma: no cover
    pass

logger = logging.getLogger(__name__)

# Types de documents lus par le service Document Intelligence (formulaires, constats...).
# Le contrat va au module Policy ; permis / CNI n'ont pas d'extracteur.
EXTRACTABLE_TYPES = {"CLAIM_FORM", "POLICE_REPORT", "REPAIR_ESTIMATE", "OTHER"}
POLICY_TYPE = "INSURANCE_POLICY"
MERGE_PRIORITY = {"CLAIM_FORM": 0, "POLICE_REPORT": 1, "REPAIR_ESTIMATE": 2, "OTHER": 3}
MERGE_FIELDS = ("accident_date", "location", "accident_type", "declared_damage", "policy_number", "vehicle_plate")


# ---------------------------------------------------------------- services (injectables)
def _default_analyze_document(path):
    from .document_intelligence import analyze_document
    return analyze_document(path)


def _default_analyze_images(paths, annotated_dir):
    from .vehicle_damage import analyze_images
    return analyze_images(paths, annotated_dir=annotated_dir)


_policy_analyzer = None


def _default_analyze_policy(pdf_path, declaration):
    global _policy_analyzer
    from .insurance_policy_analysis import GeminiLLM, PolicyAnalyzer, to_public_json

    if _policy_analyzer is None:  # modèle d'embeddings + LLM : coûteux, créés une fois
        cache = os.getenv("HACKSHIELD_POLICY_CACHE", str(Path(__file__).resolve().parents[1] / ".policy_index"))
        _policy_analyzer = PolicyAnalyzer(GeminiLLM(), cache_dir=cache)
    return to_public_json(_policy_analyzer.analyze(pdf_path, declaration))


@dataclass
class Services:
    analyze_document: Callable = _default_analyze_document
    analyze_images: Callable = _default_analyze_images
    analyze_policy: Callable = _default_analyze_policy


# ---------------------------------------------------------------- helpers
class _Audit:
    def __init__(self):
        self.entries = []

    def run(self, step, fn, *args, **kwargs):
        start = time.perf_counter()
        try:
            value, status, detail = fn(*args, **kwargs), "ok", {}
        except Exception as exc:  # noqa: BLE001 - on isole volontairement chaque service
            logger.exception("Étape %s en échec", step)
            value, status, detail = None, "error", {"error": f"{type(exc).__name__}: {exc}"}
        self.entries.append({"step": step, "status": status, "detail": detail,
                             "duration_ms": int((time.perf_counter() - start) * 1000)})
        return value, detail.get("error")


def _required_fields(accident_type):
    required = ["accident_date", "location", "accident_type", "declared_damage"]
    if accident_type == "theft":  # vol : pas de zone endommagée obligatoire
        required.remove("declared_damage")
    return required


def merge_documents(per_document: list[dict]) -> dict:
    """Fusionne les extractions : le 1er document (par priorité) qui fournit un champ l'emporte."""
    ordered = sorted(per_document, key=lambda d: MERGE_PRIORITY.get(d.get("doc_type"), 9))
    data = {k: None for k in MERGE_FIELDS}
    for doc in ordered:
        for key in MERGE_FIELDS:
            if not data[key] and (doc.get("data") or {}).get(key):
                data[key] = doc["data"][key]
    zones = []
    for doc in ordered:
        for zone in (doc.get("data") or {}).get("declared_damages") or []:
            if zone not in zones:
                zones.append(zone)
    data["declared_damages"] = zones
    missing = [f for f in _required_fields(data["accident_type"]) if not data.get(f)]
    warnings = [w for d in per_document for w in (d.get("meta") or {}).get("warnings", [])]
    return {"available": bool(per_document), "data": data, "missing_fields": missing,
            "complete": not missing, "warnings": warnings, "per_document": per_document}


# ---------------------------------------------------------------- pipeline
def run_pipeline(
    claim: dict,
    documents: list[dict],
    images: list[dict],
    annotated_dir: Optional[str] = None,
    policy_pdf: Optional[str] = None,
    services: Optional[Services] = None,
    lang: Optional[str] = None,
) -> dict:
    """
    claim     : {claim_id, policy_number, accident_date, location, description, created_at}
    documents : [{id, path, doc_type, extracted_data?}]
    images    : [{id, path}]
    policy_pdf: chemin du contrat (sinon cherché parmi `documents` de type INSURANCE_POLICY)
    """
    services = services or Services()
    audit = _Audit()

    if policy_pdf is None:
        policy_pdf = next((d["path"] for d in documents if d.get("doc_type") == POLICY_TYPE), None)

    # 1. Document Intelligence ------------------------------------------------
    per_document = []
    for doc in documents:
        if doc.get("doc_type") not in EXTRACTABLE_TYPES:
            continue
        cached = doc.get("extracted_data")
        if cached and "data" in cached:  # déjà analysé à l'upload : on ne refait pas l'OCR
            per_document.append({"id": doc.get("id"), "doc_type": doc["doc_type"], **{k: cached[k] for k in ("data", "meta") if k in cached}})
            continue
        result, error = audit.run(f"document:{doc.get('id')}", services.analyze_document, doc["path"])
        if result:
            per_document.append({"id": doc.get("id"), "doc_type": doc["doc_type"], "data": result["data"], "meta": result["meta"], "raw_extraction": result})
        else:
            per_document.append({"id": doc.get("id"), "doc_type": doc["doc_type"], "data": {}, "meta": {"warnings": [f"analysis_failed:{error}"]}})
    usable = [d for d in per_document if d.get("data")]
    document_analysis = merge_documents(usable)
    document_analysis["warnings"] += [w for d in per_document if d not in usable for w in d["meta"]["warnings"]]

    # 2. Vehicle Damage -------------------------------------------------------
    if images:
        damage, error = audit.run("vehicle_damage", services.analyze_images, [i["path"] for i in images], annotated_dir)
        damage_analysis = {**damage, "available": damage["images_analyzed"] > 0} if damage else {"available": False, "error": error}
    else:
        damage_analysis = {"available": False, "error": "no_images"}

    # 3. Policy Analysis (reçoit les faits issus des étapes 1 et 2) ----------------
    d = document_analysis["data"]
    declaration = {
        "accident_type": d.get("accident_type"),
        "accident_date": d.get("accident_date") or claim.get("accident_date"),
        "location": d.get("location") or claim.get("location"),
        "declared_damage": ", ".join(d.get("declared_damages") or []) or d.get("declared_damage"),
        "detected_damage_types": ", ".join(damage_analysis.get("classes", [])) or None,
        "description": claim.get("description"),
    }
    if not policy_pdf:
        policy_analysis = {"available": False, "coverage": "needs_review", "review_reason": "Aucun contrat d'assurance fourni."}
    else:
        policy, error = audit.run("policy_analysis", services.analyze_policy, policy_pdf, declaration)
        policy_analysis = ({**policy, "available": True} if policy
                           else {"available": False, "coverage": "needs_review", "review_reason": error})

    # 4. Fraud Detection (compare tout) ---------------------------------------------
    fraud, error = audit.run("fraud_detection", detect_fraud, claim, document_analysis, damage_analysis, claim.get("created_at"))
    fraud_analysis = fraud or {"available": False, "error": error}

    # 5. Decision Engine ------------------------------------------------------------
    details, error = audit.run("decision_engine", make_decision, document_analysis, damage_analysis, policy_analysis, fraud_analysis)
    if not details:  # même la décision peut échouer : on bascule en revue humaine
        details = {"decision": "HUMAN_REVIEW", "reasons": [{"code": "FRAUD_UNAVAILABLE", "params": {}}], "review_reasons": []}

    # 6. Reporting (explication) ------------------------------------------------------
    explanation, _ = audit.run("reporting", build_explanation, details, damage_analysis, policy_analysis, fraud_analysis, lang)

    return {
        "claim_id": claim.get("claim_id"),
        "document_analysis": document_analysis,
        "damage_analysis": damage_analysis,
        "policy_analysis": policy_analysis,
        "fraud_analysis": fraud_analysis,
        "decision": details["decision"],
        "decision_details": details,
        "explanation": explanation or [],
        "audit": audit.entries,
    }
