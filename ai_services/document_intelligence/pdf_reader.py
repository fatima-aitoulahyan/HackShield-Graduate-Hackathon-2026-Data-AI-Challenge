"""Lecture des PDF avec PyMuPDF.

- Les PDF « numériques » donnent directement leur texte.
- Les pages quasi vides (scans) sont signalées pour être traitées par l'OCR.
"""
from dataclasses import dataclass, field

import pymupdf
from PIL import Image

MIN_CHARS_PER_PAGE = 30  # en dessous, on considère la page comme scannée


@dataclass
class PdfContent:
    pages: list = field(default_factory=list)          # texte de chaque page
    scanned_pages: list = field(default_factory=list)  # index des pages à OCRiser
    page_count: int = 0

    @property
    def text(self):
        return "\n\n".join(p for p in self.pages if p.strip())


def read_pdf(path, min_chars=MIN_CHARS_PER_PAGE):
    pages, scanned = [], []
    with pymupdf.open(path) as doc:
        for index, page in enumerate(doc):
            text = page.get_text("text", sort=True).strip()
            pages.append(text)
            if len(text) < min_chars:
                scanned.append(index)
        count = doc.page_count
    return PdfContent(pages=pages, scanned_pages=scanned, page_count=count)


def render_page(path, page_index, dpi=200):
    """Convertit une page PDF en image PIL (entrée de l'OCR)."""
    with pymupdf.open(path) as doc:
        pix = doc[page_index].get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
