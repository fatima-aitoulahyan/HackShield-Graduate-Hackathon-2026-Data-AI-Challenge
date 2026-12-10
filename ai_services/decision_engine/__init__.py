"""Decision Engine : combine les résultats des modules en une décision traçable.

Principe : on ne décide jamais à partir d'un résultat absent ou invalide.
Toute incertitude -> HUMAN_REVIEW, avec TOUS les motifs listés (codes + paramètres).
"""
from .engine import COVERED, HUMAN_REVIEW, NOT_COVERED, make_decision

__all__ = ["make_decision", "COVERED", "NOT_COVERED", "HUMAN_REVIEW"]
