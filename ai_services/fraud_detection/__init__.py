"""Fraud Detection : compare les informations déclarées, extraites et détectées.

Un score de risque N'EST PAS une preuve de fraude : il sert à orienter vers un
examen humain. Les poids ci-dessous sont un point de départ, à calibrer.
"""
from .checks import WEIGHTS, detect_fraud

__all__ = ["detect_fraud", "WEIGHTS"]
