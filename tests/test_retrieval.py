import pytest

from support_assistant.config import KNOWLEDGE_DIR
from support_assistant.retrieval import Chunk, KnowledgeBase


@pytest.fixture(scope="module")
def kb():
    return KnowledgeBase.load(KNOWLEDGE_DIR)


def test_chunk_ids_are_section_headings(kb):
    ids = {c.id for c in kb.chunks}
    assert {"exchange-policy", "refund-policy", "delivered-not-received", "support-hours"} <= ids
    assert all(isinstance(c, Chunk) and c.text for c in kb.chunks)


def test_delivered_not_received_in_top_3(kb):
    ids = [c.id for c in kb.retrieve("tracking says delivered but I did not receive it")]
    assert "delivered-not-received" in ids[:3]


def test_refund_question_returns_refund_policy_first(kb):
    assert kb.retrieve("how does the refund work")[0].id == "refund-policy"


def test_retrieve_respects_k(kb):
    assert len(kb.retrieve("order", k=2)) == 2
