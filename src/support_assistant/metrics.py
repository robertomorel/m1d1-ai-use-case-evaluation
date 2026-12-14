"""Evaluation metrics: where tickets are resolved, escalation quality, intent accuracy and projected cost."""
from __future__ import annotations

from collections import Counter

from .config import MONTHLY_TICKETS


def compute_metrics(rows: list[dict], price_in: float, price_out: float, monthly_tickets: int = MONTHLY_TICKETS) -> dict:
    if not rows:
        raise ValueError("no results to score")
    n = len(rows)
    layers = Counter(r["layer"] for r in rows)
    escalated = sum(bool(r["escalated"]) for r in rows)
    with_intent = [r for r in rows if r["expected_intent"] is not None]
    llm_rows = [r for r in rows if r["tokens_in"] or r["tokens_out"]]
    avg_in = sum(r["tokens_in"] for r in llm_rows) / len(llm_rows) if llm_rows else 0.0
    avg_out = sum(r["tokens_out"] for r in llm_rows) / len(llm_rows) if llm_rows else 0.0
    llm_call_rate = len(llm_rows) / n
    cost_per_call = (avg_in * price_in + avg_out * price_out) / 1_000_000
    latencies = sorted(r["latency_ms"] for r in rows)
    return {
        "n": n,
        "pct_by_layer": {k: v / n for k, v in layers.items()},
        "escalation_rate": escalated / n,
        "automation_rate": 1 - escalated / n,
        "escalation_decision_accuracy": sum(bool(r["escalated"]) == bool(r["expect_escalation"]) for r in rows) / n,
        "intent_accuracy": (sum(r["intent"] == r["expected_intent"] for r in with_intent) / len(with_intent)) if with_intent else None,
        "llm_call_rate": llm_call_rate,
        "avg_llm_tokens_in": avg_in,
        "avg_llm_tokens_out": avg_out,
        "est_monthly_cost_usd": monthly_tickets * llm_call_rate * cost_per_call,
        "p50_latency_ms": latencies[n // 2],
        "max_latency_ms": latencies[-1],
    }
