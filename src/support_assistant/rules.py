"""Layer 1: deterministic rules for predictable, policy-type questions."""
from __future__ import annotations

import re

from .knowledge import load_sections
from .types import Response, normalize

# (pattern over normalized text, knowledge section id). Order matters only for readability:
# a message matching more than one rule is treated as ambiguous and falls through.
RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(support|service|opening|business|customer service) hours\b|\bwhat time do you (open|close)\b"), "support-hours"),
    (re.compile(r"\breturn policy\b|\bpolicy (for|on) returns?\b"), "return-policy"),
    (re.compile(r"\bexchange policy\b|\bpolicy (for|on) exchanges?\b"), "exchange-policy"),
    (re.compile(r"\brefund policy\b|\bpolicy (for|on) refunds?\b"), "refund-policy"),
    (re.compile(r"\b(delivery|shipping) (time|times|deadline|deadlines)\b|\bhow long (does|will) (shipping|delivery) take\b"), "delivery-times"),
    (re.compile(r"\bpayment (methods|options)\b|\bhow can i pay\b"), "payment-methods"),
]

RULE_INTENT: dict[str, str] = {
    "support-hours": "other",
    "return-policy": "refund",
    "exchange-policy": "exchange",
    "refund-policy": "refund",
    "delivery-times": "delivery",
    "payment-methods": "payment",
}

_NEGATIONS = {"not", "no", "don't", "dont", "never", "isn't", "isnt", "without"}
_NEGATION_WINDOW = 3
_FILLERS = {"the", "a", "an", "your", "my", "this", "that", "about", "for", "on"}


def _negated(text: str, start: int) -> bool:
    before = [t for t in re.findall(r"[a-z']+", text[:start]) if t not in _FILLERS]
    return any(tok in _NEGATIONS for tok in before[-_NEGATION_WINDOW:])


def match_rule(text: str) -> Response | None:
    """Return a canned answer when exactly one non-negated rule matches."""
    norm = normalize(text)
    hits: list[str] = []
    for pattern, source in RULES:
        m = pattern.search(norm)
        if m and not _negated(norm, m.start()):
            hits.append(source)
    if len(set(hits)) != 1:
        return None
    source = hits[0]
    return Response(
        text=load_sections()[source],
        layer="rules",
        intent=RULE_INTENT[source],
        sources=[source],
        escalated=False,
        confidence=1.0,
    )
