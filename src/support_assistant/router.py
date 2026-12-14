"""Hybrid router: guardrails -> rules -> classifier -> controlled LLM -> human, with a decision log."""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .classifier import IntentClassifier
from .config import CLASSIFIER_MIN_CONF, CLASSIFIER_TEMPLATE_CONF
from .guardrails import check_input, mask_pii
from .knowledge import load_sections
from .llm import LLMClient, answer_with_llm
from .retrieval import KnowledgeBase
from .rules import match_rule
from .types import Intent, Response, normalize

# A specific order number means a lookup in the order system, which this assistant has no access to.
_ORDER_NUMBER_RE = re.compile(
    r"\border\s*(?:number|no\.?|#)?\s*#?\d{4,}"   # "order 4821", "order #4821"
    r"|#\s*\d{4,}"                                   # "#48213"
    r"|\b\d{5,}\b"                                   # any 5+ digit number (order/tracking ids)
    r"|\b[a-z]{2}\d{8,}[a-z]{0,2}\b"                 # tracking codes like BR123456789
)
ORDER_LOOKUP_REPLY = (
    "To give you the exact status we need to look up your order in our system. "
    "I've forwarded your message with the order number to a human agent, who will reply shortly."
)
OFF_TOPIC_REPLY = (
    "I can help with orders, deliveries, exchanges, refunds, payments and cancellations. "
    "For anything else, I've forwarded your message to a human agent."
)

# Template answers the classifier layer may give for general how-to questions.
_TEMPLATES: dict[str, str] = {"exchange": "exchange-policy", "refund": "refund-policy", "cancellation": "cancellation"}
_HOW_TO_RE = re.compile(r"^(how (do|can|does) (i|you|the|it)|can i|is it possible to|what is the process)\b")


class SupportRouter:
    def __init__(self, kb: KnowledgeBase, clf: IntentClassifier, llm: LLMClient, log_path: Path | None = None) -> None:
        self.kb, self.clf, self.llm, self.log_path = kb, clf, llm, log_path

    def handle(self, message: str) -> Response:
        tokens = {"input_tokens": 0, "output_tokens": 0}
        response = self._route(message, tokens)
        self._log(message, response, tokens)
        return response

    def _route(self, message: str, tokens: dict[str, int]) -> Response:
        if (blocked := check_input(message)) is not None:
            return blocked
        if (ruled := match_rule(message)) is not None:
            return ruled

        intent, conf = self.clf.predict(message)
        if _ORDER_NUMBER_RE.search(normalize(message)):
            return Response(ORDER_LOOKUP_REPLY, "human", intent, [], True, conf)
        if intent == "other" and conf >= CLASSIFIER_MIN_CONF:
            return Response(OFF_TOPIC_REPLY, "human", intent, [], True, conf)
        if (template := self._template(message, intent, conf)) is not None:
            return template

        llm_intent: Intent | None = intent if conf >= CLASSIFIER_MIN_CONF else None
        response = answer_with_llm(message, llm_intent, self.kb.retrieve(message), self.llm)
        tokens.update(getattr(self.llm, "last_usage", None) or {})
        return response

    def _template(self, message: str, intent: Intent, conf: float) -> Response | None:
        source = _TEMPLATES.get(intent)
        if source is None or conf < CLASSIFIER_TEMPLATE_CONF or not _HOW_TO_RE.search(normalize(message)):
            return None
        return Response(load_sections()[source], "classifier", intent, [source], False, conf)

    def _log(self, message: str, response: Response, tokens: dict[str, int]) -> None:
        if self.log_path is None:
            return
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "message_masked": mask_pii(message),
            **{k: v for k, v in asdict(response).items() if k != "text"},
            "tokens_in": tokens.get("input_tokens", 0),
            "tokens_out": tokens.get("output_tokens", 0),
        }
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")
