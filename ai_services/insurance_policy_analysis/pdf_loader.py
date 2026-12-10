"""Étapes 1-2 : lire le contrat PDF et extraire le texte page par page."""
from __future__ import annotations

from dataclasses import dataclass

import pymupdf


class PolicyPDFError(Exception):
    pass


@dataclass
class PageText:
    page: int  # 1-based
    text: str


def extract_pages(pdf_path: str) -> list[PageText]:
    try:
        doc = pymupdf.open(pdf_path)
    except Exception as exc:  # fichier corrompu, protégé, introuvable...
        raise PolicyPDFError(f"Impossible d'ouvrir le PDF : {exc}") from exc

    if doc.needs_pass:
        raise PolicyPDFError("PDF protégé par mot de passe.")

    pages = [PageText(i + 1, p.get_text("text")) for i, p in enumerate(doc)]
    doc.close()

    if not any(p.text.strip() for p in pages):
        raise PolicyPDFError(
            "Aucun texte extractible : le PDF est probablement scanné. "
            "Passer par l'OCR (Module 2 / Document Intelligence) avant l'analyse."
        )
    return pages
