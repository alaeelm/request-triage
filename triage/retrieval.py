"""Hybrid retrieval: BM25 (lexical) + fastembed cosine (dense), filtered by requester group."""
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List

import numpy as np
from rank_bm25 import BM25Okapi

from .kb import KnowledgeBase, Passage

STOP = set("""a an and are as at be by can do does for from get go have how i if in is it its me my of on or our
so that the their them there they this to was we what when where which who why will with would you your yours
i'm i'd hi hello please thanks""".split())


def tokens(text: str) -> List[str]:
    return [w[:6] for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


class FastEmbedEmbedder:
    def __init__(self, cache_dir: str, model: str = "BAAI/bge-small-en-v1.5"):
        from fastembed import TextEmbedding
        self.model = TextEmbedding(model, cache_dir=cache_dir)
        self._cache: Dict[str, np.ndarray] = {}

    def embed(self, texts: List[str]) -> List[np.ndarray]:
        todo = [t for t in texts if t not in self._cache]
        if todo:
            for t, v in zip(todo, self.model.embed(todo)):
                v = np.asarray(v, dtype=np.float32)
                self._cache[t] = v / (np.linalg.norm(v) or 1.0)
        return [self._cache[t] for t in texts]


@lru_cache(maxsize=4)
def get_embedder(cache_dir: str) -> FastEmbedEmbedder:
    return FastEmbedEmbedder(cache_dir)


@dataclass
class Hit:
    passage: Passage
    bm25: float
    dense: float
    hybrid: float


class Retriever:
    def __init__(self, kb: KnowledgeBase, cfg: dict, embedder):
        self.kb, self.cfg, self.embedder = kb, cfg, embedder
        self._vec = dict(zip([p.id for p in kb.passages],
                             embedder.embed([f"{p.heading}\n{p.text}" for p in kb.passages])))

    def search(self, query: str, group: str) -> List[Hit]:
        cands = self.kb.passages_for(group)
        if not cands or not query.strip():
            return []
        bm = BM25Okapi([tokens(p.heading + " " + p.text) for p in cands])
        raw = bm.get_scores(tokens(query))
        top = max(raw) if len(raw) else 0
        qv = self.embedder.embed([query])[0]
        hits = []
        for p, b in zip(cands, raw):
            bn = float(b / top) if top > 0 else 0.0
            dense = float(max(0.0, min(1.0, float(np.dot(qv, self._vec[p.id])))))
            hyb = self.cfg["bm25_weight"] * bn + self.cfg["dense_weight"] * dense
            hits.append(Hit(p, round(bn, 4), round(dense, 4), round(hyb, 4)))
        hits = [h for h in hits if h.dense >= self.cfg["min_dense"] and h.hybrid >= self.cfg["min_hybrid"]]
        hits.sort(key=lambda h: (-h.hybrid, h.passage.id))
        return hits[: int(self.cfg["top_k"])]
