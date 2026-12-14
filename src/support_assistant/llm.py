"""Layer 3: controlled LLM. Answers only from retrieved sources; anything doubtful goes to a human."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Protocol

from .config import DEFAULT_MODEL, LLM_MAX_TOKENS, LLM_MIN_CONF, LLM_TIMEOUT_SECONDS
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .retrieval import Chunk
from .types import Intent, Response

log = logging.getLogger(__name__)

HANDOFF_REPLY = (
    "Thanks for your message. I want to make sure you get an accurate answer, "
    "so I've forwarded it to a human agent, who will reply as soon as possible."
)


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class LLMRefusal(RuntimeError):
    pass


class AnthropicClient:
    """Thin wrapper over the Anthropic Messages API. Records token usage of the last call."""

    def __init__(self, model: str | None = None) -> None:
        import anthropic  # imported lazily so tests and --offline runs need no credentials

        self.model = model or os.environ.get("SUPPORT_MODEL", DEFAULT_MODEL)
        self._client = anthropic.Anthropic(timeout=LLM_TIMEOUT_SECONDS, max_retries=2)
        self.last_usage: dict[str, int] = {"input_tokens": 0, "output_tokens": 0}

    def complete(self, system: str, user: str) -> str:
        response = self._client.messages.create(
            model=self.model,
            max_tokens=LLM_MAX_TOKENS,
            system=system,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": user}],
        )
        self.last_usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        if response.stop_reason == "refusal":
            raise LLMRefusal("model declined the request")
        return "".join(b.text for b in response.content if b.type == "text")


def _handoff(intent: Intent | None, confidence: float | None = None) -> Response:
    return Response(text=HANDOFF_REPLY, layer="human", intent=intent, sources=[], escalated=True, confidence=confidence)


def _parse(raw: str) -> dict | None:
    fenced = re.search(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    try:
        data = json.loads(fenced.group(1) if fenced else raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    answer, sources, conf = data.get("answer"), data.get("sources"), data.get("confidence")
    if not isinstance(answer, str) or not answer.strip():
        return None
    if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
        return None
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        return None
    return {"answer": answer.strip(), "sources": sources, "confidence": float(conf)}


# Commercial promises the bot must never make unless the cited policy text itself contains them.
_PROMISE_RE = re.compile(r"\d+(?:\.\d+)?\s*%|\b(coupon|voucher|discount|promo(?:tion)? code|compensation|bonus)\b", re.I)


def _unsupported_promise(answer: str, source_text: str) -> bool:
    source_lower = source_text.lower()
    return any(m.group(0).lower() not in source_lower for m in _PROMISE_RE.finditer(answer))


def answer_with_llm(question: str, intent: Intent | None, chunks: list[Chunk], client: LLMClient) -> Response:
    """Ask the LLM, then validate: well-formed, grounded in retrieved sources, confident enough."""
    user = build_user_prompt(question, intent, [(c.id, c.text) for c in chunks])
    try:
        raw = client.complete(SYSTEM_PROMPT, user)
    except Exception:  # any API/network/refusal failure must end in a human handoff, never a crash
        log.exception("LLM call failed; escalating to a human")
        return _handoff(intent)

    data = _parse(raw)
    if data is None:
        return _handoff(intent)
    allowed = {c.id for c in chunks}
    if not data["sources"] or not set(data["sources"]) <= allowed:
        return _handoff(intent, data["confidence"])
    if data["confidence"] < LLM_MIN_CONF:
        return _handoff(intent, data["confidence"])
    cited_text = " ".join(c.text for c in chunks if c.id in data["sources"])
    if _unsupported_promise(data["answer"], cited_text):
        return _handoff(intent, data["confidence"])
    return Response(
        text=data["answer"], layer="llm", intent=intent,
        sources=data["sources"], escalated=False, confidence=data["confidence"],
    )
