"""Pont entre Django et les services IA (ai_services/)."""
import logging

from ai_services.document_intelligence import analyze_document

logger = logging.getLogger(__name__)

# Le contrat est traité par le module Policy ; permis / CNI n'ont pas d'extracteur.
NOT_EXTRACTABLE = ("INSURANCE_POLICY", "DRIVER_LICENSE", "ID_CARD")


def analyze_claim_document(document):
    """Analyse un Document, stocke le JSON dans `extracted_data` et le retourne.

    En cas d'échec (PDF corrompu, OCR absent...), l'erreur est stockée au lieu de
    faire planter la requête.
    """
    try:
        result = analyze_document(document.file.path)
    except Exception as exc:
        logger.warning("Document analysis failed for document %s: %s", document.pk, exc)
        result = {"error": str(exc)}
    document.extracted_data = result
    document.save(update_fields=["extracted_data"])
    return result


def analyze_claim_documents(claim, force=False):
    """Analyse tous les documents du dossier (ceux déjà analysés sont ignorés sauf force=True)."""
    results = {}
    for document in claim.documents.exclude(doc_type__in=NOT_EXTRACTABLE):
        if force or not document.extracted_data:
            results[document.id] = analyze_claim_document(document)
    return results
