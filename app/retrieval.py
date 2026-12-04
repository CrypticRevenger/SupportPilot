"""Hybrid retrieval: BM25 keyword search + dense embeddings, fused with RRF, then re-ranked."""
from __future__ import annotations

import math
import re
import threading
from dataclasses import dataclass

import numpy as np

from . import db
from .config import settings

TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


@dataclass
class Hit:
    chunk_id: int
    doc_name: str
    page: int | None
    text: str
    score: float  # final relevance score, 0..1


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    """Combine several ranked lists of ids. Items ranked high in any list float to the top."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            fused[item] = fused.get(item, 0.0) + 1.0 / (k + rank + 1)
    return fused


class HybridRetriever:
    def __init__(self):
        from sentence_transformers import SentenceTransformer

        self.embedder = SentenceTransformer(settings.embed_model)
        self.reranker = None
        if settings.use_reranker:
            try:
                from sentence_transformers import CrossEncoder

                self.reranker = CrossEncoder(settings.rerank_model)
            except Exception:  # model download failed or offline: dense+BM25 still works
                self.reranker = None
        self._lock = threading.Lock()
        self.refresh()

    def refresh(self) -> None:
        """Reload the in-memory index from SQLite (call after ingest/delete)."""
        from rank_bm25 import BM25Okapi

        data = db.rows(
            "SELECT c.id, c.text, c.page, c.embedding, d.name FROM chunks c JOIN documents d ON d.id = c.doc_id"
        )
        with self._lock:
            self.meta = [(r["id"], r["name"], r["page"], r["text"]) for r in data]
            if data:
                self.matrix = np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in data])
                self.bm25 = BM25Okapi([tokenize(r["text"]) for r in data])
            else:
                self.matrix, self.bm25 = None, None

    def search(self, query: str, k: int | None = None, pool: int = 20) -> list[Hit]:
        k = k or settings.top_k
        with self._lock:
            if self.matrix is None:
                return []
            q = self.embedder.encode([query], normalize_embeddings=True)[0].astype(np.float32)
            dense = self.matrix @ q
            dense_rank = list(np.argsort(-dense)[:pool])
            sparse = self.bm25.get_scores(tokenize(query))
            sparse_rank = [i for i in np.argsort(-sparse)[:pool] if sparse[i] > 0]
            fused = reciprocal_rank_fusion([dense_rank, sparse_rank])
            candidates = sorted(fused, key=fused.get, reverse=True)[: max(pool // 2, k)]

            if self.reranker is not None:
                raw = self.reranker.predict([(query, self.meta[i][3]) for i in candidates])
                scores = [1 / (1 + math.exp(-float(s))) for s in raw]  # logits -> 0..1
            else:
                scores = [max(0.0, float(dense[i])) for i in candidates]

            order = sorted(range(len(candidates)), key=lambda j: scores[j], reverse=True)[:k]
            hits = []
            for j in order:
                cid, name, page, text = self.meta[candidates[j]]
                hits.append(Hit(cid, name, page, text, round(scores[j], 3)))
            return hits
