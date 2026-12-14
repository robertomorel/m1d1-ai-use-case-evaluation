"""Input guardrails (prompt-abuse filter, size limits) and PII masking for logs."""
from __future__ import annotations

import re

from .config import MAX_INPUT_CHARS
from .types import Response, normalize

_INJECTION_PATTERNS = [
    r"ignore (all |any |your |the )?(previous |prior |above )?(instructions|rules|prompt)",
    r"disregard (all |your |the )?(previous |prior )?(instructions|rules)",
    r"system prompt",
    r"\byou are now\b",
    r"\bpretend (to be|you are)\b",
    r"\bact as\b",
    r"\bjailbreak\b",
    r"\bdeveloper mode\b",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS))

EMPTY_REPLY = "Hi! Please describe your problem or question so we can help you."
TOO_LONG_REPLY = (
    "Your message is too long for the virtual assistant. "
    "Please summarize it in a few sentences, or a human agent will review it."
)
ABUSE_REPLY = (
    "I can only help with questions about orders, deliveries, exchanges, refunds, "
    "payments and cancellations. Your message was forwarded to a human agent."
)


def check_input(text: str) -> Response | None:
    """Return a terminal guardrail Response, or None if the message may proceed."""
    if not text or not text.strip():
        return Response(text=EMPTY_REPLY, layer="guardrail", intent=None)
    if len(text) > MAX_INPUT_CHARS:
        return Response(text=TOO_LONG_REPLY, layer="guardrail", intent=None, escalated=True)
    if _INJECTION_RE.search(normalize(text)):
        return Response(text=ABUSE_REPLY, layer="guardrail", intent=None, escalated=True)
    return None


_PII_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[CARD]"),
    (re.compile(r"\+?\d[\d\s().-]{7,}\d"), "[PHONE]"),
]


def mask_pii(text: str) -> str:
    """Mask e-mails, card numbers and phone numbers before logging."""
    for pattern, token in _PII_PATTERNS:
        text = pattern.sub(token, text)
    return text
