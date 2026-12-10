"""Reporting : explications lisibles + rapport PDF."""
from .explain import build_explanation
from .pdf_report import generate_pdf

__all__ = ["build_explanation", "generate_pdf"]
