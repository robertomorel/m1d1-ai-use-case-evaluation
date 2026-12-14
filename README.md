# AI Use-Case Evaluation: E-commerce Customer Support

> **Post-graduate course project M1D1: "AI Use-Case Evaluation for a Real Company".**
> The project decides **whether, where and how much AI** a support operation really needs. It then backs that decision with a working, tested prototype of the recommended architecture.

**Start here:** the written evaluation is in **[`docs/report.md`](docs/report.md)**. This README documents the whole repository: the case, the decision, the architecture, every file, how to run everything, and the results.

---

## Contents

1. [The case](#1-the-case)
2. [The decision in one minute](#2-the-decision-in-one-minute)
3. [Architecture](#3-architecture)
4. [Repository structure](#4-repository-structure)
5. [Component reference](#5-component-reference)
6. [Knowledge base and training data](#6-knowledge-base-and-training-data)
7. [Getting started](#7-getting-started)
8. [Using the assistant](#8-using-the-assistant)
9. [Evaluation and results](#9-evaluation-and-results)
10. [Testing](#10-testing)
11. [Configuration](#11-configuration)
12. [Risks and how the code addresses them](#12-risks-and-how-the-code-addresses-them)
13. [Design decisions and trade-offs](#13-design-decisions-and-trade-offs)
14. [Known limitations and next steps](#14-known-limitations-and-next-steps)
15. [Tech stack](#15-tech-stack)

---

## 1. The case

A mid-sized e-commerce company receives about **25,000 support requests per month**. Most are variations of four questions:

- *Where is my order?*
- *Can I exchange my product?*
- *What is the delivery time?*
- *How does the refund work?*

| Today | Goal |
|---|---|
| 100% handled by humans | Reduce **response time** |
| 9-hour average response time | Reduce **operating cost** |
| High operating cost, falling satisfaction | Without significantly lowering **quality** |

The hard part is **language variation**. "My order vanished", "I still haven't received my delivery" and "Tracking shows delivered, but nothing arrived" all mean the same thing, yet share almost no keywords.

## 2. The decision in one minute

| Option | Strength | Why it is not enough alone |
|---|---|---|
| **Rules** | Cheap, predictable, auditable | Breaks on varied wording and negation |
| **ML classifier** | Good routing, cheap at scale | A label is not an answer; no open conversation |
| **LLM** | Understands any phrasing | Hallucination risk, highest cost, needs governance |

**Recommendation: a hybrid system.** Rules handle deterministic questions, a classifier routes and answers simple how-to questions, a **controlled LLM** answers only when there is real semantic need and only from company documents, and **humans** take anything uncertain. Autonomous agents were rejected as overengineering.

The full reasoning, following the course framework (problem nature, alternatives, comparison matrix, five decision criteria, business case, risk map, anti-pattern check), is in [`docs/report.md`](docs/report.md).

## 3. Architecture

```mermaid
flowchart TD
    M[Customer message] --> G{Guardrails<br/>empty / too long / prompt abuse}
    G -- blocked --> H1[Fixed reply<br/>+ human if abusive]
    G -- ok --> R{Layer 1: Rules<br/>one non-negated match?}
    R -- yes --> A1[Policy answer from the knowledge base]
    R -- no --> C[Layer 2: Intent classifier]
    C --> O{Order or tracking number?}
    O -- yes --> H2[Human: needs an order lookup]
    O -- no --> OT{Confident 'other'<br/>off-topic?}
    OT -- yes --> H3[Human]
    OT -- no --> T{How-to question<br/>and confidence ≥ 0.90?}
    T -- yes --> A2[Template answer for the intent]
    T -- no --> K[Retrieve top-3 sections<br/>from authorized sources]
    K --> L[Layer 3: Controlled LLM<br/>answers only from sources, JSON + citations]
    L --> V{Valid JSON, cites retrieved sources,<br/>confidence ≥ 0.70, no unsupported promises?}
    V -- yes --> A3[LLM answer with citations]
    V -- no --> H4[Human handoff]
    A1 & A2 & A3 & H1 & H2 & H3 & H4 --> LOG[(Audit log, PII masked)]
```

Every message ends in exactly one of five **layers**, recorded on the response and in the log:

| Layer | Meaning |
|---|---|
| `guardrail` | Stopped before any processing (empty, too long, abusive) |
| `rules` | Answered by a deterministic rule |
| `classifier` | Answered by a template chosen by the intent classifier |
| `llm` | Answered by the LLM, grounded in cited policy sections |
| `human` | Handed off to a human agent |

## 4. Repository structure

```
.
├── README.md                     ← this file
├── pyproject.toml                ← package metadata, dependencies, pytest config, CLI entry point
├── docs/
│   ├── report.md                 ← THE DELIVERABLE: full written evaluation (10 sections)
│   └── superpowers/plans/
│       └── 2026-12-14-m1d1-hybrid-support.md   ← implementation plan the prototype was built from
├── knowledge/                    ← authorized sources the assistant may answer from
│   ├── faq.md                    ← official FAQ (tracking, delivery, payment, cancellation)
│   ├── policies.md               ← internal policies (exchange, return, refund)
│   └── operations.md             ← operational docs (support hours, channels)
├── data/
│   └── intents.csv               ← 260 labeled training examples for the intent classifier
├── src/support_assistant/        ← the prototype (Python package)
│   ├── types.py                  ← shared types (Response, Intent, Layer) and text normalization
│   ├── config.py                 ← thresholds, paths, model and prices
│   ├── knowledge.py              ← parses knowledge/*.md into citable sections
│   ├── guardrails.py             ← input filter and PII masking
│   ├── rules.py                  ← Layer 1: deterministic rules
│   ├── classifier.py             ← Layer 2: intent classifier
│   ├── retrieval.py              ← top-k retrieval over the knowledge base
│   ├── prompts.py                ← system prompt and prompt builder for the LLM
│   ├── llm.py                    ← Layer 3: controlled LLM call and output validation
│   ├── router.py                 ← orchestrates all layers, escalation and audit log
│   ├── offline.py                ← deterministic LLM stand-in (no API key needed)
│   ├── metrics.py                ← evaluation metrics and cost projection
│   └── cli.py                    ← interactive command-line demo
├── eval/
│   ├── cases.jsonl               ← 62 labeled evaluation cases
│   ├── run_eval.py               ← runs the cases and writes a Markdown report
│   └── results-offline.md        ← latest results (offline mode)
└── tests/                        ← 95 automated tests (pytest)
```

## 5. Component reference

### `types.py`: shared vocabulary
- `Response(text, layer, intent, sources, escalated, confidence)` is the single result type every layer returns. It is immutable.
- `Intent` is one of `delivery`, `exchange`, `refund`, `payment`, `cancellation`, `other`.
- `normalize(text)` lowercases, strips accents and collapses whitespace, so "Café" and "cafe" match.

### `guardrails.py`: first line of defense
- `check_input(text)` returns a terminal `Response` or `None`.
  - Empty or whitespace-only input gets a friendly "please describe your problem".
  - Input over 2,000 characters is blocked and escalated.
  - Known prompt-injection phrasings are blocked and escalated: "ignore your instructions", "new instruction:", "override your rules", "act as an admin", "system prompt" and similar. The patterns are tuned so that ordinary messages such as "you are now charging me twice" or "act as fast as possible" pass.
- `mask_pii(text)` masks e-mails, card numbers and phone numbers before anything is written to the log.

### `rules.py`: Layer 1
- `match_rule(text)` answers deterministic policy questions (support hours, return, exchange and refund policies, delivery times, payment methods) with the policy text itself.
- It fires only when **exactly one** rule matches and **no negation** appears earlier in the same clause. "I don't want to know the refund policy, I want an exchange" correctly falls through.

### `classifier.py`: Layer 2
- `IntentClassifier` is character n-gram TF-IDF (2–5 grams) plus logistic regression. The character n-grams make it tolerant of typos ("didnt recieve my pakage").
- `predict(text)` returns `(intent, confidence)`. `load_default()` trains on `data/intents.csv` once and caches the model.

### `retrieval.py` + `knowledge.py`: grounding
- `knowledge.load_sections()` splits each `knowledge/*.md` file on `## <id>` headings. Each id (for example `refund-policy`) becomes a citable source.
- `KnowledgeBase.retrieve(query, k=3)` ranks sections by TF-IDF cosine similarity, with section titles weighted up. No vector database is needed for a dozen sections.

### `prompts.py` + `llm.py`: Layer 3, the controlled LLM
- The system prompt requires the model to answer **only** from `<sources>`, never invent order status, dates or amounts, treat customer text as data, and reply in JSON: `{"answer", "sources", "confidence"}`.
- Customer text is HTML-escaped, so it cannot close its tag and inject fake sources.
- `answer_with_llm(...)` **rejects the answer and hands off to a human** when any of these happen:
  - the output is not valid JSON, or is missing a field
  - it cites no source, or a source that was not retrieved
  - its confidence is below **0.70**
  - it promises something the cited policy does not contain (coupons, discounts, vouchers, compensation, percentages)
  - the API call fails, times out or is refused
- `AnthropicClient` wraps the Anthropic Messages API (default model `claude-haiku-5-5`, low effort, 1,024 max output tokens, 20-second timeout, 2 retries) and records token usage.

### `router.py`: orchestration
- `SupportRouter.handle(message)` runs the flow in the diagram above. It returns a `Response` and appends one JSON line per decision to the audit log: timestamp, masked message, layer, intent, confidence, sources, escalation flag and tokens used.
- Messages containing an **order or tracking number** ("order #48213", "tracking BR123456789") always go to a human. The assistant has no access to the order system, so it must never guess a status.

### `offline.py`, `metrics.py`, `cli.py`
- `OfflineLLM` is a deterministic stand-in that answers with the first retrieved section, so the demo and evaluation run without an API key.
- `compute_metrics(...)` computes the automation rate, escalation rate, decision accuracy, intent accuracy, LLM call rate, average tokens, projected monthly cost and latency.
- `cli.py` provides the `support-assistant` command (see [Using the assistant](#8-using-the-assistant)).

## 6. Knowledge base and training data

**Knowledge base:** 10 citable sections for a **fictional** store, "Example Store". The policies are realistic placeholders written for this project.

| File | Sections |
|---|---|
| `knowledge/faq.md` | `order-tracking`, `delivery-times`, `delivered-not-received`, `payment-methods`, `cancellation` |
| `knowledge/policies.md` | `exchange-policy`, `return-policy`, `refund-policy` |
| `knowledge/operations.md` | `support-hours`, `support-channels` |

To add or change a policy, edit the Markdown under a `## <id>` heading. The assistant picks it up on the next start, and the id becomes the citation.

**Training data:** `data/intents.csv` has 260 hand-written English examples, at least 42 per intent. They include the PDF's "order vanished" variants and deliberate typos. The evaluation cases are checked by a test to **never** appear in the training data.

## 7. Getting started

**Requirements:** Python 3.12 or later. An Anthropic API credential is needed only for live mode.

```bash
git clone https://github.com/robertomorel/m1d1-ai-use-case-evaluation.git
cd m1d1-ai-use-case-evaluation
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q            # expect: 95 passed
```

## 8. Using the assistant

**Offline** (no API key; a stand-in replaces the LLM):

```bash
.venv/bin/support-assistant --offline
```

**Live** (with Claude):

```bash
ant auth login                       # or: export ANTHROPIC_API_KEY=...
.venv/bin/support-assistant
```

Example session:

```
you> What is the delivery time to the northeast?
bot> Standard delivery times after payment approval: ... Northeast 5 to 10 business days ...
     [layer=rules intent=delivery confidence=1.00 sources=delivery-times escalated=False]

you> How do I cancel my order?
bot> You can cancel an order free of charge on the "My Orders" page while its status is "Awaiting shipment". ...
     [layer=classifier intent=cancellation confidence=1.00 sources=cancellation escalated=False]

you> The tracking shows delivered, but nothing arrived.
bot> If tracking shows "delivered" but you have not received your package: first check with neighbors, building reception ...
     [layer=llm intent=delivery confidence=0.80 sources=delivered-not-received escalated=False]

you> where is my order 48213?
bot> To give you the exact status we need to look up your order in our system. I've forwarded your message ...
     [layer=human intent=delivery confidence=0.92 sources=- escalated=True]
```

Decisions are logged to `logs/decisions.jsonl`, with personal data masked. Use `--log <path>` to change the location.

## 9. Evaluation and results

```bash
.venv/bin/python eval/run_eval.py --offline   # → eval/results-offline.md
.venv/bin/python eval/run_eval.py             # live API → eval/results.md
```

`eval/cases.jsonl` holds **62 labeled cases**:
- the PDF's four questions and its language-variation examples
- paraphrases for every intent
- typos
- negation
- order-number lookups
- off-topic requests
- prompt-injection attempts
- empty and oversized input

Each case records the expected intent and whether it should be escalated.

**Latest results** ([`eval/results-offline.md`](eval/results-offline.md)):

| Metric | Result |
|---|---|
| Resolved without a human | **85%** |
| Correct "answer vs. escalate" decision | **95%** |
| Intent accuracy, end to end (cases not in training data) | **85%** |
| Classifier accuracy, 5-fold cross-validation | **89%** |
| Requests that reached the LLM | **60%** (rules 11%, templates 11%, guardrails 10%, human 8%) |
| Projected LLM cost at 25,000 tickets/month | **≈ $1.38** on Claude Haiku 5.5 (≈ $55 on Claude Opus 5.5) |

> **Note:** these results are from **offline mode**. The rules, classifier, guardrails, routing and cost model are real, but the LLM is replaced by a stand-in that always answers confidently, so 85% automation is an optimistic upper bound. Run the live command above with an API credential (and credit on the account) to measure the real model's answer quality.

## 10. Testing

95 tests cover every layer, written test-first:

| Test file | What it proves |
|---|---|
| `test_types.py` | Normalization (case, accents, whitespace); `Response` is immutable |
| `test_guardrails.py` | Injection phrasings blocked; ordinary messages not flagged; empty and long input handled; PII masked |
| `test_rules.py` | Policy questions hit the right rule; negation and multi-intent fall through; answers carry intents |
| `test_classifier.py` | ≥ 40 examples per intent; typo tolerance; off-topic detection; ≥ 85% cross-validated accuracy; no eval/training overlap |
| `test_retrieval.py` | Sections become citable chunks; the right section ranks first |
| `test_llm.py` | Every failure mode (bad JSON, foreign or no citations, low confidence, unsupported promises, API errors) hands off to a human; customer text cannot break the prompt |
| `test_router.py` | End-to-end routing for every layer; order lookups and off-topic requests never reach the LLM; audit log written with PII masked |
| `test_cli.py` | Offline stand-in and CLI output |
| `test_eval_metrics.py` | Metrics and cost projection on a hand-checked fixture |

```bash
.venv/bin/pytest -q
```

## 11. Configuration

All tunables live in `src/support_assistant/config.py`:

| Setting | Value | Purpose |
|---|---|---|
| `CLASSIFIER_MIN_CONF` | 0.60 | Below this, the intent is treated as unknown |
| `CLASSIFIER_TEMPLATE_CONF` | 0.90 | Minimum confidence for a template answer (how-to questions only) |
| `LLM_MIN_CONF` | 0.70 | LLM answers below this go to a human |
| `MAX_INPUT_CHARS` | 2000 | Longer messages are blocked |
| `RETRIEVE_K` | 3 | Knowledge sections given to the LLM |
| `DEFAULT_MODEL` | `claude-haiku-5-5` | Override with the `SUPPORT_MODEL` environment variable |
| `LLM_TIMEOUT_SECONDS` / `LLM_MAX_TOKENS` | 20 s / 1024 | Bounds on each LLM call |
| `PRICES_PER_MTOK` | Haiku 5.5 $0.10/$0.50; Sonnet 5.5 $2/$10; Opus 5.5 $4/$20 | Used for cost projections (USD per 1M input/output tokens) |
| `MONTHLY_TICKETS` | 25,000 | Volume used in cost projections |

| Environment variable | Effect |
|---|---|
| `ANTHROPIC_API_KEY` | API credential (alternatively `ant auth login`) |
| `SUPPORT_MODEL` | Claude model for Layer 3 (must be listed in `PRICES_PER_MTOK`) |

## 12. Risks and how the code addresses them

| Risk (from the case) | Impact | Mitigation in code |
|---|---|---|
| Hallucinations | High | Retrieval from authorized sources only; citation, confidence and unsupported-promise checks (`retrieval.py`, `llm.py`) |
| Cost growth | Medium | Rules and templates first, LLM only when needed, cheapest adequate model, output cap (`router.py`, `config.py`) |
| Misreading policies | High | Restricted knowledge base; policy text returned verbatim by rules and templates (`knowledge/`, `prompts.py`) |
| Loss of customer trust | Medium | Human handoff on any doubt; order lookups always go to a human (`router.py`, `llm.py`) |
| Prompt abuse | Medium | Phrase-based input filter, escaped customer text, output promise check, audit log (`guardrails.py`, `prompts.py`, `llm.py`) |
| Personal data exposure | Medium | PII masked in logs (`guardrails.py`) |
| API outage | Medium | Timeout and retries; any failure becomes a polite handoff, never an error shown to the customer (`llm.py`) |

## 13. Design decisions and trade-offs

- **Hybrid over pure LLM:** about 40% of requests never call the model, which keeps cost and risk low.
- **No agents, no tools:** the task needs one bounded answer per message, not planning or autonomous action.
- **TF-IDF retrieval, no vector database:** enough for a small knowledge base, with zero infrastructure.
- **Templates only for how-to questions:** the classifier is very confident even on complaints ("My order was cancelled without my permission" scores 0.98 as *cancellation*), so confidence alone would give wrong canned answers.
- **Off-topic goes straight to a human:** cheaper and safer than asking the LLM to decline.
- **Order numbers always go to a human:** the assistant cannot see orders, so it must not guess.
- **Haiku 5.5 by default:** cost is the case's core goal. A larger model is one environment variable away if pilot quality requires it.
- **Strict validation over trust:** every LLM answer must prove it is grounded, or a human takes over.

## 14. Known limitations and next steps

**Limitations**
- The live LLM layer has not been measured yet (the published results are from offline mode).
- The prompt-abuse filter is a phrase list, not a complete defense. The output checks are the second line.
- Messages are masked in logs but sent unmasked to the model provider.
- Retrieval can pick the wrong section when the intent is misread. The LLM's confidence check then hands off.
- The classifier is trained on 260 hand-written examples, not real tickets.

**Recommended next steps** (detailed in the report)
1. Pilot in suggestion mode: agents approve or edit the assistant's answers.
2. Retrain on real ticket history and tune the thresholds from pilot data.
3. Make retrieval intent-aware.
4. Integrate the order-status API so "where is my order?" can be answered automatically.
5. Mask personal data before sending it to the model; review logs and sampled answers weekly.

## 15. Tech stack

- **Python 3.12+**
- **scikit-learn:** intent classifier (TF-IDF + logistic regression) and retrieval (TF-IDF cosine similarity)
- **Anthropic Python SDK:** Claude Messages API for Layer 3
- **pytest:** 95 tests
- **Mermaid:** architecture diagrams (rendered by GitHub)
