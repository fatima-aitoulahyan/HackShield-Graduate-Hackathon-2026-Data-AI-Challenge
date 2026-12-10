"""Étape 3 : découper le contrat en passages.

Stratégie : découpage par clause ("Clause 2", "Article 3"...) car c'est
l'unité juridique qu'on veut citer. Une clause trop longue est redécoupée en
sous-passages qui gardent le même numéro de clause. Chaque passage conserve
sa/ses page(s) et son texte original.
"""
from __future__ import annotations

import re

from .pdf_loader import PageText
from .schemas import Passage

CLAUSE_RE = re.compile(
    r"^\s*(?:clause|article|art\.?)\s+(\d+(?:\.\d+)*)\s*(?:[:\-–—.)]|$)",
    re.IGNORECASE,
)


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    sentences = re.split(r"(?<=[.;!?])\s+", text)
    out, cur = [], ""
    for s in sentences:
        if cur and len(cur) + len(s) + 1 > max_chars:
            out.append(cur)
            cur = cur[-overlap:] + " " + s if overlap else s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def chunk_pages(
    pages: list[PageText], max_chars: int = 1200, overlap: int = 150
) -> list[Passage]:
    # 1. Aplatir en lignes (page, texte) pour suivre la page de chaque ligne.
    lines: list[tuple[int, str]] = []
    for p in pages:
        for ln in p.text.splitlines():
            if ln.strip():
                lines.append((p.page, ln.rstrip()))

    # 2. Regrouper par clause.
    sections: list[dict] = []
    for page, ln in lines:
        m = CLAUSE_RE.match(ln)
        if m or not sections:
            sections.append(
                {"clause": m.group(1) if m else None, "lines": [], "pages": []}
            )
        sections[-1]["lines"].append(ln)
        sections[-1]["pages"].append(page)

    # 3. Produire les passages (avec sous-découpage si nécessaire).
    passages: list[Passage] = []
    for sec in sections:
        full = "\n".join(sec["lines"])
        pieces = _split_long(full, max_chars, overlap)
        for piece in pieces:
            # page de début/fin du morceau : retrouver ses lignes
            first_line = piece.split("\n", 1)[0]
            last_line = piece.rsplit("\n", 1)[-1]
            pg = sec["pages"]
            ls = sec["lines"]
            start = next((pg[i] for i, l in enumerate(ls) if first_line[:60] in l), pg[0])
            end = next((pg[i] for i in range(len(ls) - 1, -1, -1) if last_line[-60:] in ls[i]), pg[-1])
            passages.append(
                Passage(
                    passage_id=f"P{len(passages) + 1}",
                    clause=sec["clause"],
                    page_start=min(start, end),
                    page_end=max(start, end),
                    text=piece,
                )
            )
    return passages
