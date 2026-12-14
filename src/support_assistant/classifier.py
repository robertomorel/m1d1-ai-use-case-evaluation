"""Layer 2: intent classifier (char n-gram TF-IDF + logistic regression)."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline

from .config import DATA_DIR
from .types import Intent, normalize


class IntentClassifier:
    def __init__(self) -> None:
        self._pipe: Pipeline = make_pipeline(
            TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True),
            LogisticRegression(alpha=0.01, max_iter=3000),
        )

    def fit(self, texts: list[str], labels: list[str]) -> "IntentClassifier":
        self._pipe.fit([normalize(t) for t in texts], labels)
        return self

    def predict(self, text: str) -> tuple[Intent, float]:
        probs = self._pipe.predict_proba([normalize(text)])[0]
        best = int(probs.argmax())
        return str(self._pipe.classes_[best]), float(probs[best])

    @classmethod
    def load_default(cls) -> "IntentClassifier":
        return _default_model(DATA_DIR / "intents.csv")


@lru_cache(maxsize=2)
def _default_model(path: Path) -> IntentClassifier:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return IntentClassifier().fit([r["text"] for r in rows], [r["intent"] for r in rows])
