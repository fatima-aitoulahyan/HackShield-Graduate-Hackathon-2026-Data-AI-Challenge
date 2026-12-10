"""Étape 7 : appel LLM avec Google Gemini."""
from __future__ import annotations

import os
import random
import time
from pathlib import Path
from typing import Protocol

from dotenv import load_dotenv
from google import genai
from google.genai import types

from .prompts import ANALYSIS_TOOL, SYSTEM_PROMPT

# Charger le .env situé à la racine de hackshield
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class LLMClient(Protocol):
    def analyze(self, user_message: str) -> dict:
        """Retourne le dict brut de submit_analysis."""
        ...


class GeminiLLM:
    def __init__(
            self,
            model: str | None = None,
            fallback_model: str | None = None,
            max_tokens: int = 4096,
            max_retries: int = 3,
            base_delay: float = 1.0,
    ):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY introuvable. Vérifiez le fichier .env."
            )

        self.client = genai.Client(api_key=api_key)
        self.model = model or os.getenv(
            "HACKSHIELD_LLM_MODEL",
            "gemini-2.5-flash",
        )
        self.fallback_model = fallback_model or os.getenv(
            "HACKSHIELD_FALLBACK_MODEL",
            "gemini-2.5-flash-lite",
        )
        self.max_tokens = max_tokens
        self.max_retries = max_retries
        self.base_delay = base_delay

        function_declaration = types.FunctionDeclaration(
            name=ANALYSIS_TOOL["name"],
            description=ANALYSIS_TOOL["description"],
            parameters_json_schema=ANALYSIS_TOOL["input_schema"],
        )

        self.tool = types.Tool(
            function_declarations=[function_declaration]
        )

    @staticmethod
    def _is_transient_error(exc: Exception) -> bool:
        msg = str(exc).lower()
        if any(code in msg for code in ("404", "not_found", "400", "invalid_argument", "403", "permission_denied")):
            return False
        return any(
            token in msg
            for token in (
                "503",
                "unavailable",
                "429",
                "resource_exhausted",
                "high demand",
                "overloaded",
                "temporarily",
                "504",
                "deadline",
            )
        )

    def _call_model(self, model_name: str, user_message: str) -> dict:
        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=user_message,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=[self.tool],
                        tool_config=types.ToolConfig(
                            function_calling_config=types.FunctionCallingConfig(
                                mode="ANY",
                                allowed_function_names=["submit_analysis"],
                            )
                        ),
                        max_output_tokens=self.max_tokens,
                        temperature=0,
                    ),
                )

                function_calls = response.function_calls or []
                for function_call in function_calls:
                    if function_call.name == "submit_analysis":
                        return dict(function_call.args or {})

                finish_reasons = [
                    getattr(candidate, "finish_reason", None)
                    for candidate in (getattr(response, "candidates", None) or [])
                ]

                raise RuntimeError(
                    "Gemini n'a pas renvoyé de sortie structurée submit_analysis. "
                    f"Modèle : {model_name} | finish_reasons : {finish_reasons} | "
                    f"Réponse : {response.text}"
                )

            except Exception as exc:
                last_exc = exc
                if not self._is_transient_error(exc) or attempt == self.max_retries:
                    raise
                sleep_for = self.base_delay * (2 ** attempt) + random.uniform(0.1, 0.5)
                time.sleep(sleep_for)

        assert last_exc is not None
        raise last_exc

    def analyze(self, user_message: str) -> dict:
        """Envoie la déclaration et les passages à Gemini avec retry et fallback."""
        try:
            return self._call_model(self.model, user_message)
        except Exception as primary_err:
            if (
                    self.fallback_model
                    and self.fallback_model != self.model
                    and self._is_transient_error(primary_err)
            ):
                return self._call_model(self.fallback_model, user_message)
            raise