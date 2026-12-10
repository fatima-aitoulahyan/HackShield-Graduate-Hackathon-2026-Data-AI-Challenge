"""Orchestration côté Django : charge le dossier, lance ai_services.pipeline, enregistre tout."""
import logging
from pathlib import Path

from django.conf import settings
from django.core.files.base import File

from ai_services.pipeline import run_pipeline
from ai_services.reporting import generate_pdf

from .models import AuditLog, Claim, ClaimAnalysis

logger = logging.getLogger(__name__)

DECISION_TO_STATUS = {
    "COVERED": Claim.Status.APPROVED,
    "NOT_COVERED": Claim.Status.REJECTED,
    "HUMAN_REVIEW": Claim.Status.MANUAL_REVIEW,
}


class AnalysisAlreadyRunning(Exception):
    pass


def _media_rel(path):
    return str(Path(path).resolve().relative_to(Path(settings.MEDIA_ROOT).resolve()))


def run_analysis(claim, pipeline=None):
    """Lance l'analyse complète (synchrone) et retourne le ClaimAnalysis."""
    pipeline = pipeline or run_pipeline
    existing = ClaimAnalysis.objects.filter(claim=claim).first()
    if existing and existing.run_status == ClaimAnalysis.RunStatus.RUNNING:
        raise AnalysisAlreadyRunning(claim.claim_id)

    analysis, _ = ClaimAnalysis.objects.update_or_create(
        claim=claim,
        defaults={"run_status": ClaimAnalysis.RunStatus.RUNNING, "error": "", "decision": "PENDING"},
    )
    claim.status = Claim.Status.PROCESSING
    claim.save(update_fields=["status", "updated_at"])
    claim.audit_logs.all().delete()

    documents = list(claim.documents.all())
    images = list(claim.images.all())
    annotated_dir = Path(settings.MEDIA_ROOT) / "claims" / claim.claim_id / "annotated"

    try:
        result = pipeline(
            claim={
                "claim_id": claim.claim_id,
                "policy_number": claim.policy_number,
                "accident_date": claim.accident_date.isoformat(),
                "location": claim.location,
                "description": claim.description,
                "created_at": claim.created_at.date().isoformat(),
            },
            documents=[{"id": d.id, "path": d.file.path, "doc_type": d.doc_type, "extracted_data": d.extracted_data}
                       for d in documents],
            images=[{"id": i.id, "path": i.image.path} for i in images],
            annotated_dir=str(annotated_dir),
            policy_pdf=getattr(settings, "DEFAULT_POLICY_PDF", None) or None,
        )

        # résultats par document / par photo
        by_doc = {d["id"]: d for d in result["document_analysis"]["per_document"]}
        for doc in documents:
            if doc.id in by_doc and by_doc[doc.id].get("data"):
                doc.extracted_data = {k: by_doc[doc.id][k] for k in ("data", "meta") if k in by_doc[doc.id]}
                doc.save(update_fields=["extracted_data"])
        for image, per in zip(images, result["damage_analysis"].get("per_image", [])):
            image.detections = per.get("detections", [])
            if per.get("annotated_image") and Path(per["annotated_image"]).exists():
                image.annotated_image.name = _media_rel(per["annotated_image"])
            image.save(update_fields=["detections", "annotated_image"])

        analysis.document_result = result["document_analysis"]
        analysis.damage_result = result["damage_analysis"]
        analysis.policy_result = result["policy_analysis"]
        analysis.fraud_result = result["fraud_analysis"]
        analysis.decision = result["decision"]
        analysis.decision_details = result["decision_details"]
        analysis.explanation = result["explanation"]
        analysis.run_status = ClaimAnalysis.RunStatus.COMPLETED
        analysis.save()

        _build_report(claim, analysis)
        AuditLog.objects.bulk_create([AuditLog(claim=claim, **e) for e in result["audit"]])
        claim.status = DECISION_TO_STATUS[result["decision"]]
    except Exception as exc:  # noqa: BLE001
        logger.exception("Analyse du dossier %s en échec", claim.claim_id)
        analysis.run_status = ClaimAnalysis.RunStatus.FAILED
        analysis.decision = "HUMAN_REVIEW"
        analysis.error = f"{type(exc).__name__}: {exc}"
        analysis.save()
        AuditLog.objects.create(claim=claim, step="pipeline", status="error", detail={"error": analysis.error})
        claim.status = Claim.Status.MANUAL_REVIEW

    claim.save(update_fields=["status", "updated_at"])
    return analysis


def build_results_payload(claim, analysis):
    return {
        "claim_id": claim.claim_id,
        "status": analysis.run_status,
        "claim_status": claim.status,
        "document_analysis": analysis.document_result,
        "damage_analysis": analysis.damage_result,
        "policy_analysis": analysis.policy_result,
        "fraud_analysis": analysis.fraud_result,
        "decision": analysis.decision,
        "explanation": analysis.explanation,
        "error": analysis.error or None,
    }


def _build_report(claim, analysis):
    tmp = Path(settings.MEDIA_ROOT) / "claims" / claim.claim_id / "reports" / f"rapport_{claim.claim_id}.pdf"
    generate_pdf(build_results_payload(claim, analysis), tmp)
    analysis.report_file.name = _media_rel(tmp)
    analysis.save(update_fields=["report_file"])
