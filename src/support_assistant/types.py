"""Shared types and text normalization used by every layer."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Literal

Intent = Literal["delivery", "exchange", "refund", "payment", "cancellation", "other"]
Layer = Literal["guardrail", "rules", "classifier", "llm", "human"]

INTENTS: tuple[str, ...] = ("delivery", "exchange", "refund", "payment", "cancellation", "other")


@dataclass(frozen=True)
class Response:
    text: str
    layer: Layer
    intent: Intent | None
    sources: list[str] = field(default_factory=list)
    escalated: bool = False
    confidence: float | None = None


def normalize(text: str) -> str:
    """Lowercase, strip accents and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    no_marks = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", no_marks.lower()).strip()
