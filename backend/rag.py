"""
Semantic RAG: embeddings + cosine similarity for query routing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

import faiss  # type: ignore
import numpy as np
from sentence_transformers import SentenceTransformer

from backend.config import (
    EMBEDDING_MODEL,
    KNOWLEDGE_BASE_PATH,
    SIMILARITY_THRESHOLD,
    TOP_K_RETRIEVAL,
)


class RetrievedChunk(NamedTuple):
    """A chunk retrieved from the knowledge base."""

    id: str
    question: str
    answer: str
    score: float


class SemanticRAG:
    """RAG with semantic routing via cosine similarity."""

    def __init__(
        self,
        knowledge_path: Path | None = None,
        model_name: str | None = None,
        similarity_threshold: float | None = None,
        top_k: int | None = None,
    ):
        self.knowledge_path = knowledge_path or KNOWLEDGE_BASE_PATH
        self.model_name = model_name or EMBEDDING_MODEL
        self.threshold = similarity_threshold if similarity_threshold is not None else SIMILARITY_THRESHOLD
        self.top_k = top_k if top_k is not None else TOP_K_RETRIEVAL
        self._model: SentenceTransformer | None = None
        self._items: list[dict] = []
        self._texts: list[str] = []
        self._embeddings: np.ndarray | None = None
        self._index: faiss.IndexFlatIP | None = None

    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def load_knowledge_base(self) -> None:
        """Load JSON knowledge base and compute embeddings for each item (question + answer)."""
        with open(self.knowledge_path, encoding="utf-8") as f:
            data = json.load(f)
        self._items = data.get("items", [])
        self._texts = [
            f"Q: {item['question']}\nA: {item['answer']}"
            for item in self._items
        ]
        if self._texts:
            raw_embeddings = self.model.encode(self._texts, convert_to_numpy=True)
            # Normalize so inner product in FAISS is cosine similarity.
            norms = np.linalg.norm(raw_embeddings, axis=1, keepdims=True) + 1e-9
            self._embeddings = (raw_embeddings / norms).astype("float32")

            dim = self._embeddings.shape[1]
            self._index = faiss.IndexFlatIP(dim)
            self._index.add(self._embeddings)
        else:
            dim = self.model.get_sentence_embedding_dimension()
            self._embeddings = np.empty((0, dim), dtype="float32")
            self._index = None

    def retrieve(self, query: str) -> tuple[list[RetrievedChunk], float]:
        """
        Semantic retrieval: embed query, compute cosine similarity, return top-k chunks.
        Returns (list of retrieved chunks, best similarity score).
        """
        if not self._items or self._embeddings is None or self._embeddings.size == 0 or self._index is None:
            return [], 0.0

        q_embedding = self.model.encode([query], convert_to_numpy=True)
        # Normalize query to match cosine similarity in FAISS index.
        q_norm = q_embedding / (np.linalg.norm(q_embedding, axis=1, keepdims=True) + 1e-9)
        k = min(self.top_k, len(self._items))
        scores, indices = self._index.search(q_norm.astype("float32"), k)
        scores = scores[0]
        indices = indices[0]
        chunks = [
            RetrievedChunk(
                id=self._items[i]["id"],
                question=self._items[i]["question"],
                answer=self._items[i]["answer"],
                score=float(scores[idx]),
            )
            for idx in range(k)
            for i in [int(indices[idx])]
        ]
        best_score = float(scores[0]) if len(scores) else 0.0
        return chunks, best_score

    def should_use_knowledge_base(self, best_score: float) -> bool:
        """Route: use knowledge base only if best similarity >= threshold."""
        return best_score >= self.threshold

    def format_context(self, chunks: list[RetrievedChunk]) -> str:
        """Format retrieved chunks as context string for the LLM."""
        parts = []
        for c in chunks:
            parts.append(f"Q: {c.question}\nA: {c.answer}")
        return "\n\n---\n\n".join(parts)


# Singleton for app use
_rag: SemanticRAG | None = None


def get_rag() -> SemanticRAG:
    global _rag
    if _rag is None:
        _rag = SemanticRAG()
        _rag.load_knowledge_base()
    return _rag
