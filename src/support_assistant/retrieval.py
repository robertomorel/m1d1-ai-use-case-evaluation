"""Retrieval over the authorized knowledge base (TF-IDF cosine similarity, no vector DB)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import RETRIEVE_K
from .knowledge import load_sections
from .types import normalize

_TITLE_WEIGHT = 3


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str


class KnowledgeBase:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        self._vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        # Index the section title (id) with extra weight: "refund-policy" -> "refund policy",
        # so a short query like "how does the refund work" lands on the topical section.
        docs = [normalize(f"{(c.id.replace('-', ' ') + ' ') * _TITLE_WEIGHT}{c.text}") for c in chunks]
        self._matrix = self._vec.fit_transform(docs)

    @classmethod
    def load(cls, directory: Path) -> "KnowledgeBase":
        return cls([Chunk(id=k, text=v) for k, v in load_sections(Path(directory)).items()])

    def retrieve(self, query: str, k: int = RETRIEVE_K) -> list[Chunk]:
        scores = cosine_similarity(self._vec.transform([normalize(query)]), self._matrix)[0]
        order = scores.argsort()[::-1][:k]
        return [self.chunks[i] for i in order]
