"""Service Document Intelligence : fichier (PDF / image) -> JSON structuré.

Usage :
    from ai_services.document_intelligence import analyze_document
    result = analyze_document("formulaire.pdf")
    result["data"]  -> {"accident_date": "2026-12-05", "location": "Casablanca", ...}
    result["meta"]  -> source du texte, avertissements, champs manquants, complétude...
"""
from pathlib import Path

from PIL import Image

from . import ocr
from .extractor import extract_fields
from .llm import llm_available, llm_extract
from .ocr import OcrUnavailable
from .pdf_reader import read_pdf, render_page
from .validator import validate_extraction

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp"}
RAW_TEXT_LIMIT = 6000


class DocumentIntelligenceError(Exception):
    pass


def extract_text(path):
    """Retourne (texte, source, nombre_de_pages, avertissements)."""
    ext = Path(path).suffix.lower()
    warnings = []

    if ext == ".pdf":
        content = read_pdf(path)
        pages, source = list(content.pages), "pdf_text"
        if content.scanned_pages:
            if ocr.is_available():
                for index in content.scanned_pages:
                    pages[index] = ocr.ocr_image(render_page(path, index))
                source = "ocr" if len(content.scanned_pages) == content.page_count else "pdf_text+ocr"
            else:
                warnings.append("ocr_unavailable_for_scanned_pages")
        text = "\n\n".join(p for p in pages if p.strip())
        return text, source, content.page_count, warnings

    if ext in IMAGE_EXTENSIONS:
        if not ocr.is_available():
            raise OcrUnavailable("Tesseract est requis pour lire une image.")
        with Image.open(path) as image:
            return ocr.ocr_image(image), "image_ocr", 1, warnings

    if ext == ".txt":
        return Path(path).read_text(encoding="utf-8", errors="ignore"), "text_file", 1, warnings

    raise DocumentIntelligenceError(f"Format non supporté : '{ext}'")


def analyze_document(file_path, use_llm=True, today=None):
    text, source, pages, warnings = extract_text(file_path)
    if not text.strip():
        raise DocumentIntelligenceError("Aucun texte n'a pu être extrait du document.")

    report = validate_extraction(extract_fields(text), today=today)
    used_llm = False

    if use_llm and report["missing_fields"] and llm_available():
        extra = llm_extract(text, report["missing_fields"])
        merged = extract_fields(text)
        for key, value in extra.items():
            if value and not merged.get(key):
                merged[key] = value
        if extra:
            report = validate_extraction(merged, today=today)
            used_llm = True

    return {
        "data": report["data"],
        "meta": {
            "source": source,
            "pages": pages,
            "used_llm": used_llm,
            "is_valid": report["is_valid"],
            "completeness": report["completeness"],
            "missing_fields": report["missing_fields"],
            "warnings": warnings + report["warnings"],
        },
        "raw_text": text[:RAW_TEXT_LIMIT],
    }
