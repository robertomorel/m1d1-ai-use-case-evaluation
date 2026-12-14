import pytest

from support_assistant.rules import match_rule


@pytest.mark.parametrize(
    "msg, source",
    [
        ("what are your support hours?", "support-hours"),
        ("What is your return policy", "return-policy"),
        ("Return Policy?", "return-policy"),
        ("delivery time to the northeast", "delivery-times"),
        ("How long does shipping take?", "delivery-times"),
        ("exchange policy", "exchange-policy"),
        ("refund policy please", "refund-policy"),
        ("which payment methods do you accept?", "payment-methods"),
    ],
)
def test_deterministic_questions_hit_a_rule(msg, source):
    r = match_rule(msg)
    assert r is not None
    assert r.layer == "rules"
    assert r.sources == [source]
    assert r.confidence == 1.0
    assert r.escalated is False


@pytest.mark.parametrize(
    "msg",
    [
        "I don't want a refund, I want an exchange",
        "not asking about the return policy, my item is broken",
        "my order vanished",
        "Tracking shows delivered, but nothing arrived.",
    ],
)
def test_negated_or_semantic_messages_fall_through(msg):
    assert match_rule(msg) is None


def test_rule_answer_text_comes_from_knowledge_base():
    r = match_rule("support hours")
    assert "Monday to Friday" in r.text


@pytest.mark.parametrize(
    "msg, intent",
    [("refund policy", "refund"), ("return policy", "refund"), ("exchange policy", "exchange"),
     ("delivery times", "delivery"), ("payment methods", "payment"), ("support hours", "other")],
)
def test_rule_answers_carry_an_intent(msg, intent):
    assert match_rule(msg).intent == intent


def test_negation_anywhere_earlier_in_the_clause_blocks_the_rule():
    assert match_rule("I don't want to know the refund policy, I want an exchange") is None


def test_negation_in_an_earlier_clause_does_not_block_the_rule():
    r = match_rule("I don't know where to look. What is your return policy?")
    assert r is not None and r.sources == ["return-policy"]
