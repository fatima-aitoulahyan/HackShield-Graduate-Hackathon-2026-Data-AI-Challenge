"""Étape 5 : stockage des passages dans FAISS (index exact, similarité cosinus)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

try:  # FAISS est le moteur principal ; repli NumPy si absent ou bloqué (ex. AppLocker)
    import faiss
except Exception:  # ImportError, OSError (DLL bloquée)...
    faiss = None

from .embeddings import Embedder
from .schemas import Passage, RetrievedPassage


class _NumpyFlatIP:
    """Équivalent exact de faiss.IndexFlatIP (recherche brute force)."""

    def __init__(self, dim: int):
        self.vectors = np.zeros((0, dim), dtype="float32")

    def add(self, vecs: np.ndarray) -> None:
        self.vectors = np.vstack([self.vectors, vecs.astype("float32")])

    def search(self, q: np.ndarray, k: int):
        sims = q @ self.vectors.T
        ids = np.argsort(-sims, axis=1)[:, :k]
        return np.take_along_axis(sims, ids, axis=1), ids


class PolicyVectorStore:
    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self.backend = "faiss" if faiss else "numpy"
        # vecteurs normalisés => produit scalaire = cosinus
        self.index = faiss.IndexFlatIP(embedder.dim) if faiss else _NumpyFlatIP(embedder.dim)
        self.passages: list[Passage] = []

    def add(self, passages: list[Passage]) -> None:
        if not passages:
            return
        vecs = self.embedder.encode([p.text for p in passages])
        self.index.add(vecs)
        self.passages.extend(passages)

    def search(self, query: str, k: int = 4) -> list[RetrievedPassage]:
        if not self.passages:
            return []
        q = self.embedder.encode([query])
        scores, ids = self.index.search(q, min(k, len(self.passages)))
        return [
            RetrievedPassage(passage=self.passages[i], score=float(s), query=query)
            for s, i in zip(scores[0], ids[0])
            if i != -1
        ]

    # --- persistance (évite de ré-embedder le même contrat) ---
    def save(self, directory: str | Path) -> None:
        d = Path(directory)
        d.mkdir(parents=True, exist_ok=True)
        if self.backend == "faiss":
            faiss.write_index(self.index, str(d / "index.faiss"))
        else:
            np.save(d / "vectors.npy", self.index.vectors)
        (d / "passages.json").write_text(
            json.dumps([p.model_dump() for p in self.passages], ensure_ascii=False),
            encoding="utf-8",
        )
        (d / "meta.json").write_text(json.dumps({"embedder": self.embedder.name}))

    @classmethod
    def load(cls, directory: str | Path, embedder: Embedder) -> "PolicyVectorStore":
        d = Path(directory)
        meta = json.loads((d / "meta.json").read_text())
        if meta["embedder"] != embedder.name:
            raise ValueError("Index construit avec un autre modèle d'embeddings.")
        store = cls(embedder)
        if (d / "index.faiss").exists() and faiss:
            store.index = faiss.read_index(str(d / "index.faiss"))
            store.backend = "faiss"
        elif (d / "vectors.npy").exists():
            store.index = _NumpyFlatIP(embedder.dim)
            store.index.vectors = np.load(d / "vectors.npy")
            store.backend = "numpy"
        else:
            raise ValueError("Index incompatible avec le moteur disponible.")
        store.passages = [
            Passage(**p) for p in json.loads((d / "passages.json").read_text("utf-8"))
        ]
        return store
