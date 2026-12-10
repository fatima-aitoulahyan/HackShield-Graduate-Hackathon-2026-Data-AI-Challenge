"""Orchestration RAG + validation des preuves.

Principe de sécurité : le LLM PROPOSE, le code VÉRIFIE. Une clause n'est
retenue que si (1) son passage a bien été récupéré, (2) la citation existe
mot pour mot dans ce passage, (3) le montant éventuel figure dans la citation.
Page et passage original viennent des métadonnées, jamais du LLM.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Optional

from .chunker import chunk_pages
from .embeddings import Embedder, default_embedder
from .llm import LLMClient
from .pdf_loader import extract_pages
from .prompts import USER_TEMPLATE, format_passages
from .schemas import (
    ApplicableClause, ClauseType, Coverage, PolicyAnalysis, RetrievedPassage,
)
from .vector_store import PolicyVectorStore

# Requêtes complémentaires : la déclaration seule ramène la garantie, mais
# rarement les exclusions ou la franchise, pourtant décisives.
COMPLEMENTARY_QUERIES = [
    "exclusions : dommages non couverts, dommages volontaires, faute intentionnelle",
    "franchise : montant restant à la charge de l'assuré",
    "plafond de garantie et limites d'indemnisation",
]

_NUM_RE = re.compile(r"\d{1,3}(?:[ \u00a0\u202f.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip()


def _numbers(text: str) -> set[float]:
    vals = set()
    for m in _NUM_RE.findall(text):
        s = re.sub(r"[ \u00a0\u202f]", "", m)
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):  # séparateur de milliers
            s = re.sub(r"[.,]", "", s)
        else:
            s = s.replace(",", ".")
        try:
            vals.add(float(s))
        except ValueError:
            pass
    return vals


def declaration_to_text(declaration: str | dict) -> str:
    if isinstance(declaration, str):
        return declaration.strip()
    return "\n".join(f"{k}: {v}" for k, v in declaration.items() if v not in (None, ""))


class PolicyAnalyzer:
    def __init__(
        self,
        llm: LLMClient,
        embedder: Optional[Embedder] = None,
        cache_dir: str | Path | None = None,
        top_k: int = 4,
        max_passages: int = 8,
        min_relevance: float = 0.05,
    ):
        self.llm = llm
        self.embedder = embedder or default_embedder()
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.top_k = top_k
        self.max_passages = max_passages
        self.min_relevance = min_relevance  # à calibrer selon le modèle d'embeddings

    # ---------- indexation (étapes 1 à 5) ----------
    def build_store(self, pdf_path: str) -> PolicyVectorStore:
        key = None
        if self.cache_dir:
            digest = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()[:16]
            key = self.cache_dir / f"{digest}-{self.embedder.name}"
            if (key / "meta.json").exists():
                try:
                    return PolicyVectorStore.load(key, self.embedder)
                except Exception:
                    pass  # cache illisible ou d'un autre moteur : on reconstruit
        passages = chunk_pages(extract_pages(pdf_path))
        store = PolicyVectorStore(self.embedder)
        store.add(passages)
        if key:
            store.save(key)
        return store

    # ---------- récupération (étape 6) ----------
    def retrieve(self, store: PolicyVectorStore, claim_text: str) -> list[RetrievedPassage]:
        best: dict[str, RetrievedPassage] = {}
        for q in [claim_text, *COMPLEMENTARY_QUERIES]:
            for r in store.search(q, self.top_k):
                cur = best.get(r.passage.passage_id)
                if cur is None or r.score > cur.score:
                    best[r.passage.passage_id] = r
        ranked = sorted(best.values(), key=lambda r: r.score, reverse=True)
        return ranked[: self.max_passages]

    # ---------- analyse complète ----------
    def analyze(
        self, pdf_path: str, declaration: str | dict, include_evidence: bool = True
    ) -> PolicyAnalysis:
        claim_text = declaration_to_text(declaration)
        if not claim_text:
            return PolicyAnalysis(
                coverage=Coverage.NEEDS_REVIEW, review_reason="Déclaration vide."
            )

        store = self.build_store(pdf_path)
        retrieved = self.retrieve(store, claim_text)
        evidence = retrieved if include_evidence else []

        if not retrieved or retrieved[0].score < self.min_relevance:
            return PolicyAnalysis(
                coverage=Coverage.NEEDS_REVIEW,
                review_reason="Aucun passage du contrat n'est suffisamment pertinent.",
                retrieved_passages=evidence,
            )

        raw = self.llm.analyze(
            USER_TEMPLATE.format(declaration=claim_text, passages=format_passages(retrieved))
        )
        return self._validate(raw, retrieved, evidence)

    # ---------- validation déterministe ----------
    def _validate(self, raw: dict, retrieved: list[RetrievedPassage], evidence) -> PolicyAnalysis:
        by_id = {r.passage.passage_id: r.passage for r in retrieved}
        warnings: list[str] = []
        clauses: list[ApplicableClause] = []
        seen: set[tuple[str, str]] = set()

        for item in raw.get("applicable_clauses", []):
            pid = item.get("passage_id")
            passage = by_id.get(pid)
            label = f"clause {item.get('clause')!r} ({pid})"
            if passage is None:
                warnings.append(f"Écartée : {label} — passage inconnu.")
                continue
            quote = (item.get("quote") or "").strip()
            if not quote or _norm(quote) not in _norm(passage.text):
                warnings.append(f"Écartée : {label} — citation absente du passage.")
                continue
            try:
                ctype = ClauseType(item.get("type"))
            except ValueError:
                warnings.append(f"Écartée : {label} — type invalide.")
                continue
            # Le numéro de clause fait foi côté contrat s'il a été détecté.
            number = passage.clause or str(item.get("clause") or "").strip()
            if not number:
                warnings.append(f"Écartée : {label} — numéro de clause inconnu.")
                continue
            if (number, ctype.value) in seen:
                continue
            amount = item.get("amount")
            currency = item.get("currency")
            if amount is not None and float(amount) not in _numbers(quote):
                warnings.append(f"Montant {amount} non vérifiable dans la clause {number} : ignoré.")
                amount = currency = None
            seen.add((number, ctype.value))
            clauses.append(
                ApplicableClause(
                    clause=number, type=ctype, reason=str(item.get("reason", "")).strip(),
                    amount=amount, currency=currency if amount is not None else None,
                    page=passage.page_start, page_end=passage.page_end,
                    passage_id=passage.passage_id, passage=passage.text, quote=quote,
                )
            )

        coverage, review_reason = self._decide(raw, clauses, warnings)
        return PolicyAnalysis(
            coverage=coverage, applicable_clauses=clauses,
            review_reason=review_reason, warnings=warnings, retrieved_passages=evidence,
        )

    @staticmethod
    def _decide(raw, clauses, warnings) -> tuple[Coverage, Optional[str]]:
        asked = raw.get("coverage")
        has_cov = any(c.type == ClauseType.COVERAGE for c in clauses)
        has_excl = any(c.type == ClauseType.EXCLUSION for c in clauses)
        llm_reason = raw.get("review_reason") or None

        if asked == "needs_review":
            return Coverage.NEEDS_REVIEW, llm_reason or "Preuves insuffisantes selon l'analyse."
        if asked == "covered":
            if has_excl:
                return Coverage.NEEDS_REVIEW, "Garantie et exclusion citées simultanément : contradiction."
            if not has_cov:
                return Coverage.NEEDS_REVIEW, "Aucune clause de garantie vérifiée ne justifie la couverture."
            return Coverage.COVERED, None
        if asked == "not_covered":
            if not has_excl:
                return Coverage.NEEDS_REVIEW, (
                    "Aucune exclusion explicite vérifiée : l'absence de garantie "
                    "trouvée ne prouve pas la non-couverture."
                )
            return Coverage.NOT_COVERED, None
        return Coverage.NEEDS_REVIEW, "Réponse du LLM non exploitable."


def to_public_json(analysis: PolicyAnalysis, with_evidence: bool = True) -> dict:
    """Format de sortie : compatible avec l'exemple, enrichi des preuves."""
    clauses = []
    for c in analysis.applicable_clauses:
        d = {"clause": c.clause, "type": c.type.value, "reason": c.reason}
        if c.amount is not None:
            d["amount"] = int(c.amount) if float(c.amount).is_integer() else c.amount
            if c.currency:
                d["currency"] = c.currency
        if with_evidence:
            d.update(page=c.page, quote=c.quote, passage=c.passage, passage_id=c.passage_id)
        clauses.append(d)
    out = {"coverage": analysis.coverage.value, "applicable_clauses": clauses}
    if analysis.review_reason:
        out["review_reason"] = analysis.review_reason
    if analysis.warnings:
        out["warnings"] = analysis.warnings
    return out
