"""Extraction de secours par LLM (Gemini), utilisée uniquement pour les champs manquants.

Active si la librairie `google-genai` est installée ET si GEMINI_API_KEY est défini.
Modèle : variable DOC_INTEL_LLM_MODEL (défaut ci-dessous).
Le résultat du LLM passe ensuite par validator.py comme tout le reste.
"""
import json
import logging
import os
import re

from .constants import ACCIDENT_TYPES, DAMAGE_ZONES

logger = logging.getLogger(__name__)
DEFAULT_MODEL = "gemini-2.5-flash"
MAX_CHARS = 8000

SYSTEM_PROMPT = f"""Tu extrais des informations d'un document de déclaration de sinistre automobile.
Réponds UNIQUEMENT avec un objet JSON valide, sans texte autour ni balises markdown.
Clés : accident_date (YYYY-MM-DD ou null), location (ville, ou null),
accident_type (une valeur parmi {sorted(ACCIDENT_TYPES)} ou null),
declared_damages (liste de valeurs parmi {sorted(DAMAGE_ZONES)}),
policy_number (ou null), vehicle_plate (ou null).
N'invente rien : si l'information n'est pas dans le texte, mets null ou []."""


def llm_available() -> bool:
    if not os.getenv("GEMINI_API_KEY"):
        return False
    try:
        from google import genai  # noqa: F401
        return True
    except ImportError:
        return False


def _parse_json_dict(raw_text: str) -> dict:
    text = (raw_text or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return {}
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}


def llm_extract(text: str, missing_fields: list[str] | tuple[str, ...] | None = None) -> dict:
    """Retourne un dict (éventuellement vide). Ne lève jamais d'exception."""
    if not llm_available():
        return {}
    try:
        from google import genai
        from google.genai import types

        api_key = os.getenv("GEMINI_API_KEY")
        client = genai.Client(api_key=api_key)

        hint = (
            f"\nChamps prioritaires à retrouver : {', '.join(missing_fields)}."
            if missing_fields
            else ""
        )
        model = os.getenv("DOC_INTEL_LLM_MODEL", DEFAULT_MODEL)

        response = client.models.generate_content(
            model=model,
            contents=text[:MAX_CHARS],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT + hint,
                response_mime_type="application/json",
                max_output_tokens=1024,
                temperature=0,
            ),
        )
        return _parse_json_dict(getattr(response, "text", "") or "")
    except Exception as exc:  # réseau, quota, JSON invalide...
        logger.warning("LLM extraction failed: %s", exc)
        return {}