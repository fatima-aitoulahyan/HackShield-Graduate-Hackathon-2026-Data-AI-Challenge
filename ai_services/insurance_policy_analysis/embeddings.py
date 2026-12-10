"""Étape 4 : embeddings.

- SentenceTransformerEmbedder : production (multilingue FR/AR/EN).
- HashingEmbedder : secours local sans téléchargement (tests, CI). Purement
  lexical (n-grammes de caractères) : bien moins fin que le vrai modèle.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    dim: int
    name: str

    def encode(self, texts: list[str]) -> np.ndarray:  # (n, dim) float32, L2-normalisés
        ...


def _normalize_rows(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (x / norms).astype("float32")


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
        from sentence_transformers import SentenceTransformer

        self.name = model_name
        self._model = SentenceTransformer(model_name)
        self.dim = self._model.get_sentence_embedding_dimension()

    def encode(self, texts: list[str]) -> np.ndarray:
        vecs = self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        return _normalize_rows(vecs)


class HashingEmbedder:
    def __init__(self, dim: int = 1024, ngram_range: tuple[int, int] = (3, 5)):
        self.dim = dim
        self.ngram_range = ngram_range
        self.name = f"hashing-{dim}-{ngram_range[0]}-{ngram_range[1]}"

    @staticmethod
    def _clean(text: str) -> str:
        text = unicodedata.normalize("NFKD", text.lower())
        text = "".join(c for c in text if not unicodedata.combining(c))
        return re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", text).strip()

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype="float32")
        lo, hi = self.ngram_range
        for i, t in enumerate(texts):
            for word in self._clean(t).split():
                w = f" {word} "
                for n in range(lo, hi + 1):
                    for j in range(max(len(w) - n + 1, 0)):
                        h = hashlib.md5(w[j : j + n].encode()).digest()
                        out[i, int.from_bytes(h[:4], "little") % self.dim] += 1.0
        return _normalize_rows(out)


def default_embedder() -> Embedder:
    try:
        return SentenceTransformerEmbedder()
    except Exception:  # package absent ou modèle non téléchargeable
        return HashingEmbedder()
