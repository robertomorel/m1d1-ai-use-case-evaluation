import pytest

from support_assistant.metrics import compute_metrics

ROWS = [
    # rules answer, correct intent, no escalation expected
    {"layer": "rules", "intent": "refund", "expected_intent": "refund", "escalated": False,
     "expect_escalation": False, "tokens_in": 0, "tokens_out": 0, "latency_ms": 1.0},
    # llm answer, correct intent
    {"layer": "llm", "intent": "delivery", "expected_intent": "delivery", "escalated": False,
     "expect_escalation": False, "tokens_in": 1000, "tokens_out": 200, "latency_ms": 900.0},
    # llm consulted then escalated, wrong intent, escalation was expected
    {"layer": "human", "intent": "payment", "expected_intent": "refund", "escalated": True,
     "expect_escalation": True, "tokens_in": 3000, "tokens_out": 600, "latency_ms": 1100.0},
    # guardrail block, no intent expected, escalation expected
    {"layer": "guardrail", "intent": None, "expected_intent": None, "escalated": True,
     "expect_escalation": True, "tokens_in": 0, "tokens_out": 0, "latency_ms": 0.5},
]


def test_compute_metrics_on_hand_checked_fixture():
    m = compute_metrics(ROWS, price_in=0.10, price_out=0.50, monthly_tickets=25_000)
    assert m["n"] == 4
    assert m["pct_by_layer"] == {"rules": 0.25, "llm": 0.25, "human": 0.25, "guardrail": 0.25}
    assert m["escalation_rate"] == 0.5
    assert m["automation_rate"] == 0.5
    assert m["escalation_decision_accuracy"] == 1.0
    assert m["intent_accuracy"] == pytest.approx(2 / 3)
    assert m["llm_call_rate"] == 0.5
    assert m["avg_llm_tokens_in"] == 2000
    assert m["avg_llm_tokens_out"] == 400
    # per LLM call: (2000*0.10 + 400*0.50)/1e6 = 0.0004 USD; 25k tickets * 0.5 calls/ticket * 0.0004
    assert m["est_monthly_cost_usd"] == pytest.approx(5.0)


def test_empty_results_are_rejected():
    with pytest.raises(ValueError):
        compute_metrics([], price_in=0.1, price_out=0.5)
