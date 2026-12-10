"""Modèles de données du Module 4 (Insurance Policy Analysis)."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Coverage(str, Enum):
    COVERED = "covered"
    NOT_COVERED = "not_covered"
    NEEDS_REVIEW = "needs_review"  # preuves insuffisantes -> examen humain


class ClauseType(str, Enum):
    COVERAGE = "coverage"      # garantie
    EXCLUSION = "exclusion"    # exclusion
    DEDUCTIBLE = "deductible"  # franchise
    LIMIT = "limit"            # plafond
    CONDITION = "condition"    # condition / obligation de l'assuré


class Passage(BaseModel):
    """Un passage du contrat, avec sa provenance exacte."""
    passage_id: str
    clause: Optional[str] = None   # numéro de clause détecté ("2", "4.1"...)
    page_start: int                # numérotation à partir de 1
    page_end: int
    text: str                      # texte ORIGINAL, jamais reformulé


class RetrievedPassage(BaseModel):
    passage: Passage
    score: float
    query: str


class ApplicableClause(BaseModel):
    clause: str
    type: ClauseType
    reason: str
    amount: Optional[float] = None
    currency: Optional[str] = None
    # Preuves, remplies par le code (pas par le LLM) :
    page: int
    page_end: int
    passage_id: str
    passage: str   # passage original complet
    quote: str     # extrait exact cité par le LLM, vérifié dans `passage`


class PolicyAnalysis(BaseModel):
    coverage: Coverage
    applicable_clauses: list[ApplicableClause] = Field(default_factory=list)
    review_reason: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)
    retrieved_passages: list[RetrievedPassage] = Field(default_factory=list)
