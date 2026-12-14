# M1D1: Hybrid Customer-Support Assistant

Course project: an AI use-case evaluation for e-commerce customer support, plus a working prototype of the recommended architecture.

- **Report:** [`docs/report.md`](docs/report.md)
- **Prototype:** `src/support_assistant/` (rules → intent classifier → controlled LLM with retrieval → human handoff)
- **Evaluation:** `eval/cases.jsonl` (62 cases), `eval/run_eval.py`, results in `eval/results-offline.md`

## Layout

| Path | Purpose |
|---|---|
| `knowledge/` | Authorized sources: FAQ, policies, operations (fictional "Example Store") |
| `data/intents.csv` | Labeled training data for the intent classifier (252 rows, 6 intents) |
| `src/support_assistant/guardrails.py` | Empty/too-long/prompt-abuse filter, PII masking for logs |
| `src/support_assistant/rules.py` | Layer 1: deterministic policy answers |
| `src/support_assistant/classifier.py` | Layer 2: TF-IDF + logistic-regression intent classifier |
| `src/support_assistant/retrieval.py` | Top-k retrieval over the knowledge base |
| `src/support_assistant/llm.py`, `prompts.py` | Layer 3: controlled Claude call, validated JSON with citations |
| `src/support_assistant/router.py` | Orchestration, escalation and JSONL audit log |
| `src/support_assistant/cli.py` | Interactive demo |
| `src/support_assistant/metrics.py` | Evaluation metrics and cost projection |

## Setup

Requires Python 3.12 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
```

## Try it

Without an API key (a canned stand-in replaces the LLM):

```bash
.venv/bin/support-assistant --offline
```

With Claude (default model `claude-haiku-5-5`; change it with `SUPPORT_MODEL`):

```bash
export ANTHROPIC_API_KEY=...       # or sign in with `ant auth login`
.venv/bin/support-assistant
```

Each answer shows which layer handled it, the detected intent, its confidence, the sources cited and whether it was escalated. Decisions are logged to `logs/decisions.jsonl` with personal data masked.

## Evaluate

```bash
.venv/bin/python eval/run_eval.py --offline   # writes eval/results-offline.md
.venv/bin/python eval/run_eval.py             # live API, writes eval/results.md
```
