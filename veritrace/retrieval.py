"""Citation-grounded retrieval: BM25 over an in-memory document corpus.

This is the retrieval core in the spirit of prism (streaming live RAG):
documents can be added at any time (a live stream), and every search
result carries the source document id, title and the exact snippet that
matched, so an answer built on top of it can cite its evidence instead
of asking the reader to trust it.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "for", "is", "are",
    "what", "which", "how", "does", "do", "with", "on", "at", "by", "be",
}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


@dataclass
class Document:
    doc_id: str
    title: str
    text: str
    source: str = ""
    _tokens: list[str] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        self._tokens = tokenize(f"{self.title} {self.text}")


@dataclass
class Citation:
    doc_id: str
    title: str
    source: str
    score: float
    snippet: str

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "source": self.source,
            "score": round(self.score, 4),
            "snippet": self.snippet,
        }


class BM25Index:
    """Incremental BM25 index. add() is O(document), search() is O(corpus).

    Documents arriving later (a live document stream) are searchable
    immediately; document frequencies update incrementally.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._docs: dict[str, Document] = {}
        self._df: Counter[str] = Counter()
        self._total_len = 0

    def __len__(self) -> int:
        return len(self._docs)

    def add(self, doc: Document) -> None:
        if doc.doc_id in self._docs:  # replace: back out old frequencies
            old = self._docs[doc.doc_id]
            for term in set(old._tokens):
                self._df[term] -= 1
            self._total_len -= len(old._tokens)
        self._docs[doc.doc_id] = doc
        for term in set(doc._tokens):
            self._df[term] += 1
        self._total_len += len(doc._tokens)

    def add_many(self, docs: list[Document]) -> int:
        for doc in docs:
            self.add(doc)
        return len(docs)

    def _idf(self, term: str) -> float:
        n = len(self._docs)
        df = self._df.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int = 3) -> list[Citation]:
        terms = tokenize(query)
        if not terms or not self._docs:
            return []
        avg_len = self._total_len / len(self._docs)
        scored: list[tuple[float, Document]] = []
        for doc in self._docs.values():
            tf = Counter(doc._tokens)
            length_norm = 1 - self.b + self.b * (len(doc._tokens) / avg_len)
            score = 0.0
            for term in terms:
                freq = tf.get(term, 0)
                if freq:
                    score += self._idf(term) * (freq * (self.k1 + 1)) / (
                        freq + self.k1 * length_norm
                    )
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            Citation(
                doc_id=doc.doc_id,
                title=doc.title,
                source=doc.source,
                score=score,
                snippet=self._snippet(doc, terms),
            )
            for score, doc in scored[:top_k]
        ]

    @staticmethod
    def _snippet(doc: Document, terms: list[str], width: int = 220) -> str:
        text = doc.text.strip()
        lowered = text.lower()
        positions = [lowered.find(t) for t in terms if lowered.find(t) >= 0]
        if not positions:
            return text[:width]
        start = max(0, min(positions) - 60)
        snippet = text[start : start + width].strip()
        return ("…" if start > 0 else "") + snippet + (
            "…" if start + width < len(text) else ""
        )
