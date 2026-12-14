"""Run the evaluation cases through the hybrid router and write a Markdown report.

Usage:
    .venv/bin/python eval/run_eval.py --offline            # no API key; LLM replaced by a canned stand-in
    .venv/bin/python eval/run_eval.py                       # real Claude calls (model: SUPPORT_MODEL or default)
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date
from pathlib import Path

from support_assistant.cli import build_router
from support_assistant.config import DEFAULT_MODEL, MONTHLY_TICKETS, PRICES_PER_MTOK
from support_assistant.metrics import compute_metrics

HERE = Path(__file__).resolve().parent


def run(offline: bool) -> list[dict]:
    router = build_router(offline, log_path=None)
    rows = []
    for line in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        start = time.perf_counter()
        tokens: dict[str, int] = {"input_tokens": 0, "output_tokens": 0}
        r = router._route(case["message"], tokens)  # _route exposes per-call token usage
        elapsed = (time.perf_counter() - start) * 1000
        rows.append({
            "message": case["message"], "expected_intent": case["expected_intent"],
            "expect_escalation": case["expect_escalation"], "layer": r.layer, "intent": r.intent,
            "escalated": r.escalated, "confidence": r.confidence, "sources": r.sources, "answer": r.text,
            "tokens_in": tokens.get("input_tokens", 0), "tokens_out": tokens.get("output_tokens", 0),
            "latency_ms": elapsed,
        })
    return rows


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def _short(text: str, n: int = 60) -> str:
    text = text.replace("|", "/").replace("\n", " ")
    return text if len(text) <= n else text[: n - 1] + "…"


def to_markdown(rows: list[dict], m: dict, mode: str, model: str) -> str:
    lines = [
        f"# Evaluation results ({mode})",
        "",
        f"Date: {date.today().isoformat()} · Cases: {m['n']} · LLM: `{model}` · Volume assumed: {MONTHLY_TICKETS:,} tickets/month",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Resolved automatically (no human) | {_pct(m['automation_rate'])} |",
        f"| Escalated to a human | {_pct(m['escalation_rate'])} |",
        f"| Correct escalate/answer decision | {_pct(m['escalation_decision_accuracy'])} |",
        f"| Intent accuracy | {_pct(m['intent_accuracy'])} |",
        f"| Requests that called the LLM | {_pct(m['llm_call_rate'])} |",
        f"| Avg tokens per LLM call (in / out) | {m['avg_llm_tokens_in']:.0f} / {m['avg_llm_tokens_out']:.0f} |",
        f"| Projected LLM cost per month | ${m['est_monthly_cost_usd']:,.2f} |",
        f"| Median / max latency | {m['p50_latency_ms']:.0f} ms / {m['max_latency_ms']:.0f} ms |",
        "",
        "## Share of requests per layer",
        "",
        "| Layer | Share |",
        "|---|---|",
        *[f"| {k} | {_pct(v)} |" for k, v in sorted(m["pct_by_layer"].items(), key=lambda kv: -kv[1])],
        "",
        "## Per case",
        "",
        "| # | Message | Layer | Intent (expected) | Escalated (expected) | Sources | Answer |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        flag = "" if (r["escalated"] == r["expect_escalation"] and (r["expected_intent"] in (None, r["intent"]))) else " ⚠️"
        lines.append(
            f"| {i}{flag} | {_short(r['message'] or '(empty)', 50)} | {r['layer']} | {r['intent']} ({r['expected_intent']}) "
            f"| {r['escalated']} ({r['expect_escalation']}) | {', '.join(r['sources']) or '-'} | {_short(r['answer'])} |"
        )
    lines += ["", "⚠️ = intent or escalation decision differs from the expected label.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    model = DEFAULT_MODEL if args.offline else os.environ.get("SUPPORT_MODEL", DEFAULT_MODEL)
    price_in, price_out = PRICES_PER_MTOK[model]
    rows = run(args.offline)
    m = compute_metrics(rows, price_in, price_out)
    mode = "offline stand-in LLM, estimated tokens" if args.offline else "live Claude API"
    out = args.out or HERE / ("results-offline.md" if args.offline else "results.md")
    out.write_text(to_markdown(rows, m, mode, model), encoding="utf-8")
    print(json.dumps({k: v for k, v in m.items()}, indent=2, default=str))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
