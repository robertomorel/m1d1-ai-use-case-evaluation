# AI Use-Case Evaluation for a Real Company

**Case:** customer support for a mid-sized e-commerce company
**Course project:** M1D1, practical project
**Deliverables:** this report and a working prototype of the recommended architecture (`src/support_assistant/`), evaluated on 62 test cases (`eval/`).

> The company in the prototype, "Example Store", is fictional. Its policies (`knowledge/`) are realistic placeholders written for this project.

---

## 1. Problem Definition

A mid-sized e-commerce company receives about **25,000 support requests per month**. Most of them are variations of a few questions:

- Where is my order?
- Can I exchange my product?
- What is the delivery time?
- How does the refund work?

**Current situation**

- Every request is handled by a human agent.
- Average first response time is **9 hours**.
- Operating cost is high and grows with volume.
- Customer satisfaction is slowly declining.

**Business goal:** reduce **response time** and **operating cost** without significantly lowering service quality.

**What success looks like (measurable):**

| KPI | Today | Target after rollout |
|---|---|---|
| Median first response time | 9 h | < 1 min for automated answers; < 2 h for escalated tickets |
| Share of requests resolved without a human | 0% | ≥ 50% in the pilot, ≥ 70% at scale |
| Cost per ticket | 100% human | Fall in line with the automation rate |
| CSAT (customer satisfaction) | declining | At least equal to the current level |
| Wrong-policy answers (audited sample) | n/a | < 1% |

---

## 2. Nature of the Problem

Applying the course's framework:

| Category | Assessment | Why |
|---|---|---|
| Deterministic | **Partially** | Policies (exchange window, refund timing, delivery times, support hours) are fixed facts that rules can return. |
| Prediction (ML) | **No** | There is nothing to forecast. The task is understanding a message and answering it. |
| Language / interpretation | **Yes** | Customers describe the same problem in many different ways. |
| Autonomy / agents | **Limited** | No multi-step planning is needed. The only "action" is to answer or to hand off to a human. |

Many questions are highly predictable (exchange policy, delivery times, return rules), but the **wording varies a lot**. These three messages mean the same thing:

- "My order vanished."
- "I still haven't received my delivery."
- "The tracking shows delivered, but nothing arrived."

A keyword such as "delivered" appears in only one of them, and in that one it means the opposite of a successful delivery.

**Conclusion:** the problem is neither purely deterministic nor one that needs complex autonomy. Its dominant category is **language plus semantic interpretation**, which makes it a natural candidate for an LLM, but only for the share of traffic that actually needs one.

---

## 3. Alternatives Considered

### Alternative A: rule-based system

- **Approach:** structured flows and keyword or pattern matching. Example: *if the message mentions "refund policy", return the refund policy.*
- **Strengths:** very low cost, fully predictable, easy to audit, simple to build.
- **Weaknesses and risks:** brittle with varied wording (it fails on "my order vanished"), inflexible, and maintenance grows with every new scenario. It is also easily fooled by negation: "I *don't* want a refund" contains "refund".
- **Cost:** low.

### Alternative B: machine-learning intent classifier

- **Approach:** train a classifier over intents (delivery, exchange, refund, payment, cancellation, other), then route each one to a predefined answer.
- **Strengths:** handles wording better than rules, scales cheaply, good for routing.
- **Weaknesses and risks:** needs labeled data, cannot hold an open conversation or combine facts, and the model needs ongoing maintenance. A label is not an answer: "My order was cancelled without my permission" and "How do I cancel?" share an intent but need very different replies.
- **Cost:** medium.

### Alternative C: LLM-based assistant

- **Approach:** an LLM reads the message and answers using the company's internal policies.
  Example: *"The tracking says delivered, but I didn't receive it."* The system interprets the context, looks up the right policy (check with neighbors, wait 1 business day, then open a carrier investigation) and writes a contextual reply.
- **Strengths:** excellent language understanding, adapts to any phrasing, best user experience.
- **Weaknesses and risks:** hallucinations, inconsistent answers, the highest operating cost per request, and it needs validation and governance.
- **Cost:** high per request.

---

## 4. Comparison Matrix

| Criterion | Rules | ML | LLM |
|---|---|---|---|
| Fit for predictable questions | High | Medium | Medium |
| Semantic handling | Low | Medium | High |
| Appropriate complexity | High | Medium | Medium |
| Data required | Low | High | Medium |
| Explainability | Very high | Medium | Low |
| Cost efficiency | High | Medium | Low |
| User experience | Medium | Medium | High |

No column wins every row. Rules win on cost and explainability, and the LLM wins on language and experience. This is the first sign that the answer is a combination.

---

## 5. The Five Decision Criteria

**Criterion 1: Predictability.** Many requests are repetitive and predictable, so **rules are still the right tool for part of the problem.** In the prototype's evaluation, the rules layer alone answered 11% of the cases, the classifier's templates another 11%, and the guardrails closed 10%, all at zero LLM cost.

**Criterion 2: Semantic need.** There is real ambiguity, natural language, and many ways to say the same thing. **This favors an LLM** for the messages that rules and templates cannot answer safely.

**Criterion 3: Required complexity.** Autonomous agents are not justified. The scenario needs no multi-step planning, no continuous decision-making and no complex autonomous execution. **An agent architecture would be overengineering.** The prototype makes one bounded LLM call per request and uses no tools.

**Criterion 4: Data volume.** 25,000 tickets per month is enough data for ML. However, an **LLM adds value right away, without first building a large labeled dataset.** The prototype's classifier was trained on only 260 hand-written examples and reaches 89% accuracy in 5-fold cross-validation (85% end-to-end intent accuracy on the 62 evaluation cases, none of which appear in the training data). The real ticket history would improve it a lot.

**Criterion 5: Explainability.** Support must be consistent, traceable and compliant with internal policy. **This rules out a fully generative solution without controls.** In the prototype, every answer carries the IDs of the policy sections it used, and every decision is written to an audit log.

---

## 6. Final Recommendation: a Hybrid System

The recommendation is **not** to use rules, ML or an LLM alone. It is to use each one where the nature of the request calls for it, with controls around the generative part.

```mermaid
flowchart TD
    M[Customer message] --> G{Guardrails<br/>empty / too long / prompt abuse}
    G -- blocked --> H1[Fixed reply<br/>+ human if abusive]
    G -- ok --> R{Layer 1: Rules<br/>one non-negated match?}
    R -- yes --> A1[Policy answer from the knowledge base]
    R -- no --> C[Layer 2: Intent classifier]
    C --> O{Specific order number?}
    O -- yes --> H2[Human: needs an order lookup]
    O -- no --> OT{Confident 'other'<br/>off-topic?}
    OT -- yes --> H3[Human]
    OT -- no --> T{How-to question<br/>and confidence ≥ 0.90?}
    T -- yes --> A2[Template answer for the intent]
    T -- no --> K[Retrieve top-3 sections<br/>from authorized sources]
    K --> L[Layer 3: Controlled LLM<br/>answer only from sources, JSON + citations]
    L --> V{Valid JSON, cites retrieved sources,<br/>confidence ≥ 0.70?}
    V -- yes --> A3[LLM answer with citations]
    V -- no --> H4[Human handoff]
    A1 & A2 & A3 & H1 & H2 & H3 & H4 --> LOG[(Audit log, PII masked)]
```

**Layer 1: Rules** (`rules.py`). Handles the deterministic cases: return policy, support hours, standard delivery times, payment methods. It answers only when exactly one rule matches and no negation word comes right before the keyword ("I don't want a refund…" falls through).

**Layer 2: Classification** (`classifier.py`). Detects the intent and separates simple cases from complex ones. It answers directly only for general how-to questions ("How do I cancel my order?") at high confidence. It sends off-topic requests and specific order lookups straight to a human, and passes everything else to the LLM along with the detected intent.

**Layer 3: Controlled LLM** (`llm.py`, `prompts.py`, `retrieval.py`). Used only when there is a real semantic need. It sees **only the three most relevant sections** of the authorized sources:

- the official FAQ (`knowledge/faq.md`)
- internal policies (`knowledge/policies.md`)
- operational documentation (`knowledge/operations.md`)

The model must reply in JSON with the answer, the IDs of the sources it used and a confidence score. The answer is rejected and **handed to a human** if the JSON is malformed, if it cites a source that was not retrieved, if it cites none, if confidence is below 0.70, or if the API fails or refuses. The default model is Claude Haiku 5.5 (`claude-haiku-5-5`, $0.10 / $0.50 per million input/output tokens) at low effort. It is configurable through `SUPPORT_MODEL` if the pilot shows a larger model is needed.

**Human escalation** covers low-confidence answers, specific order lookups (the assistant has no access to the order system, so it must never invent a tracking status), off-topic requests and abuse.

---

## 7. Business Case

**Cost reduction: less dependence on human agents.**
In the offline evaluation, **85% of the 62 cases were closed without a human**: 11% by rules, 11% by classifier templates, 60% by the LLM layer and 3% by guardrail replies asking the customer to describe the problem. The offline LLM stand-in is always confident, so 85% is an optimistic upper bound. A conservative planning figure for a pilot is **50–70% automation**.

Illustrative staffing effect (assumption: one agent handles about 1,000 tickets per month):

| Automation rate | Tickets still handled by people | Agents needed (approx.) |
|---|---|---|
| 0% (today) | 25,000 | 25 |
| 50% | 12,500 | 13 |
| 70% | 7,500 | 8 |

**LLM cost is small next to that.** Only 60% of requests reach the LLM, at about 520 input and 80 output tokens each, so the projected bill at 25,000 tickets per month is roughly **$1–2 per month on Claude Haiku 5.5** (and roughly **$55** even on Claude Opus 5.5). The hybrid design is what keeps this low: 40% of requests never call the model.

**Faster responses: instant answers for repetitive requests.**
Automated answers take milliseconds for rules and templates and a few seconds with the LLM, compared with 9 hours today. Escalated tickets also get faster, because the human queue shrinks by the automation rate.

**Better quality: more consistent answers.**
Rule and template answers are the policy text itself. LLM answers must cite the policy sections they used, so the same question gets the same facts.

**Scalability: growth without proportional hiring.**
Extra volume mostly lands on the automated layers, whose cost per ticket is close to zero.

**Measured evidence from the prototype** (`eval/results-offline.md`, 62 cases):

| Metric | Result |
|---|---|
| Resolved without a human | 85% |
| Correct "answer vs. escalate" decision | 95% |
| Intent accuracy, end to end (cases not in training data) | 85% |
| Classifier accuracy, 5-fold cross-validation | 89% |
| Requests that reached the LLM | 60% |
| Projected monthly LLM cost at 25k tickets | ≈ $1.38 (Haiku 5.5) |

> These numbers come from an **offline run**: a stand-in that answers from the first retrieved source replaced the real model, and token counts are estimated. Rules, classifier, guardrails, routing and costs are real. The answer quality of the LLM layer still has to be measured with `python eval/run_eval.py` and an API key, which writes `eval/results.md`.

**What the offline run already revealed:** for some messages ("Can I get the same jacket in green instead?") the top retrieved section is the wrong one. With the real model, the confidence and citation checks should turn these into a human handoff rather than a wrong answer. The fix to try first in the pilot is to use the classifier's intent to choose which sections are retrieved.

---

## 8. Risk Map

| Risk | Impact | Mitigation | Where it lives in the prototype |
|---|---|---|---|
| Hallucinations | High | Retrieval from authorized sources only + output validation (citations must be retrieved IDs, confidence threshold, no coupons/discounts/percentages that the cited policy does not contain) | `retrieval.py`, `llm.py::answer_with_llm` |
| Cost growth | Medium | Thresholds and routing: rules and templates first, LLM only for semantic cases, cheapest adequate model at low effort, max 1,024 output tokens | `router.py`, `config.py` |
| Misreading policies | High | Restricted knowledge base, policy text returned verbatim by rules and templates, the system prompt forbids inventing dates or amounts | `knowledge/`, `prompts.py` |
| Loss of customer trust | Medium | Human escalation on any doubt; messages containing an order or tracking number go to a human, because the assistant cannot see the order system | `router.py`, `llm.py::_handoff` |
| Misuse / prompt abuse | Medium | Input filter for known injection phrasings and a length cap (a phrase list, not a complete defense), customer text escaped and marked as data in the prompt, output check that blocks promises not in policy, monitoring through the audit log | `guardrails.py`, `prompts.py`, `llm.py` |
| Personal data exposure | Medium | E-mails, card numbers and phone numbers are masked before logging. Messages sent to the model provider are not masked yet; masking them is a pilot item | `guardrails.py::mask_pii` |
| Model or API outage | Medium | Timeout (20 s) with retries; any failure becomes a human handoff, never an error shown to the customer | `llm.py` |

---

## 9. Anti-Pattern Check

- **Using AI because of hype: avoided.** The decision follows the nature of the problem. Rules and templates handle about a fifth of the traffic without AI generation.
- **Overengineering: avoided.** No agents, no tools, no vector database. Plain TF-IDF retrieval is enough for a knowledge base of a dozen sections.
- **Ignoring cost: avoided.** The hybrid architecture avoids unnecessary token use, and cost is measured per request and projected monthly.
- **Ignoring risk: avoided.** Risks are mapped explicitly, and each one has a test-covered control in code (91 automated tests).

---

## 10. Executive Conclusion

The best result is not "AI everywhere". It is a **hybrid system** in which:

- **rules** resolve the deterministic cases,
- a **classifier** routes requests and answers simple how-to questions,
- an **LLM** handles semantic complexity, grounded in company policy,
- **controls** (validation, thresholds, human escalation and audit logs) keep the operation safe.

**Recommended next steps**

1. **Pilot (4–6 weeks):** run the assistant in suggestion mode. Agents see its answer and approve or edit it. Measure precision per layer and the escalation rate.
2. **Calibrate:** retrain the classifier on real ticket history, tune the 0.70 / 0.90 thresholds from pilot data, and make retrieval intent-aware.
3. **Go live in stages:** first rules and templates, then LLM answers for the intents with the best pilot precision.
4. **Integrate order lookups:** connect the order-status API so "where is my order 48213?" can be answered automatically, since it is the most frequent question.
5. **Operate:** review the audit log weekly, have humans review a sample of LLM answers, and trigger alerts on spikes in escalations or cost.

The decision is strategic, not only technical.

> **Key lesson:** the most valuable skill is not knowing how to implement AI. It is knowing when to use it, when not to, and how much AI the problem really needs.
