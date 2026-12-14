"""Deterministic stand-in for the LLM so the demo and eval run without an API key."""
from __future__ import annotations

import json
import re


class OfflineLLM:
    """Answers with the first two sentences of the first retrieved source."""

    def __init__(self) -> None:
        self.last_usage = {"input_tokens": 0, "output_tokens": 0}

    def complete(self, system: str, user: str) -> str:
        m = re.search(r'<source id="([^"]+)">\s*(.*?)\s*</source>', user, re.DOTALL)
        if not m:
            return json.dumps({"answer": "No information.", "sources": [], "confidence": 0.0})
        sentences = re.split(r"(?<=[.!?])\s+", m.group(2))
        # Rough token estimate (~4 chars/token) so offline runs still produce cost figures.
        self.last_usage = {"input_tokens": (len(system) + len(user)) // 4, "output_tokens": 80}
        return json.dumps({"answer": " ".join(sentences[:2]), "sources": [m.group(1)], "confidence": 0.8})
