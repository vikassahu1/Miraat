# AI Architecture Review

> Inputs: `REPOSITORY_AUDIT.md` §5–6, `MARKET_RESEARCH.md`. Accessed external sources 2026-12-04.
> Exact names, ids and constants are in `CONVENTIONS.md`; this document explains the design.
> Status: the target architecture is **Decided** except the triage model. The final BART-vs-LLM triage choice is **gated by the Phase 3 eval** (DECISIONS D4).

## 1. Current model architecture

| Stage | Model | Mode | Output | Failure behaviour |
|---|---|---|---|---|
| Probing question | Gemini 2.5 Flash, T=1.0 | free text | string | fixed fallback string |
| Initial triage | `facebook/bart-large-mnli` (local CPU, ~1.6 GB) | zero-shot NLI, `multi_label=True`, 12 labels | top-3 scores, renormalised | model load failure → `[]` → HTTP 500 |
| Answer evaluation | Gemini 2.5 Flash, T=1.0 | prompt-based JSON (`PydanticOutputParser`) | `Verdict{category, reasoning, confidence}` | `{}` → belief silently unchanged |
| Belief update | Python | `×(1+c)` / `×(1−c/2)` + normalise | dict | invalid category ignored |
| Stop rule | Python | top ≥ 0.90 | category or None | no max turns, so it can loop |
| Next question | Gemini 2.5 Flash, T=1.0 | `with_structured_output(QuestionGenerationPlan)` | question + reasoning | fallback string |
| Scoring | Python | per-instrument functions | (score, band) | **incorrect for most instruments** |
| Report | Gemini 2.5 Flash ×3 | free prose | 3 paragraphs + fixed disclaimer | "Error generating content…" rendered |

```mermaid
flowchart TD
  U[User text] --> R1[redact_pii] --> R2[redact_pii again] --> K{keyword crisis? turn 1 only}
  K -- hit --> E[HTTP 422 rendered as 'Error']
  K -- no --> P[LLM probing question]
  P --> U2[User answer] --> BART[BART zero-shot top-3, renormalised]
  BART --> Q[LLM differentiating question]
  Q --> U3[User answer] --> J[LLM Verdict: one winner + confidence]
  J --> BU[multiplicative update] --> S{top >= 0.90?}
  S -- no --> Q
  S -- yes, broad --> SUB[uniform prior over subcategories] --> Q
  S -- yes, sub --> T[look up test] --> F[questionnaire form] --> SC[scoring — buggy] --> REP[3 LLM report calls]
```

## 2. What is wrong with it (beyond the bugs)

1. **The LLM effectively controls the funnel.** One unconstrained "winner" per answer, at temperature 1.0, with a large multiplicative step, means a couple of LLM opinions decide the route. Results aren't reproducible run-to-run.
2. **No "no evidence" outcome.** Every answer, including "I don't know", "what's the weather" or an injection attempt, must support some category.
3. **The BART top-3 is a hard gate.** Evidence for a 4th category is discarded forever.
4. **The belief state isn't a probability model.** The constants are untuned (the TODO at `conversation_service.py:189`) and the numbers can't be interpreted.
5. **No termination guarantee, no out-of-scope route, no abstain.**
6. **Safety is outside the loop.** It is checked once, keyword-only, and not on questionnaire answers.
7. **Report prose is unconstrained** and framed as an "AI psychologist". It can state things the score does not support.
8. **No observability or evaluation.** "5–7 turns" and "accuracy" can't be known.

## 3. Which parts should be deterministic vs. LLM

| Responsibility | Deterministic | LLM | Why |
|---|---|---|---|
| State transitions, stop rules, max turns | ✅ | | Must be predictable, testable and auditable |
| Crisis handling (response + routing lock) | ✅ (plus LLM detector as a second layer) | detection only | The response must never depend on generation |
| Belief update math | ✅ | | Must be a testable pure function |
| Instrument wording, options, scoring, bands | ✅ | | Validated instruments may not be altered |
| Mapping free text → evidence per category | | ✅ | Needs language understanding; BART is the baseline |
| Wording the next question empathetically | | ✅ (bounded) | Real benefit; constrained by a probe target + post-checks |
| Choosing *what* to probe | ✅ (policy picks the top-2 pair + dimension) | | Keeps the LLM from steering |
| Report: score, band, next steps | ✅ templates | | Factual, must match the scoring |
| Report: short reflection of what the user shared | | ✅ (optional, grounded) | Adds warmth; checked for unsupported claims |

## 4. Approaches compared

| Criterion | A — current hybrid (BART + Gemini judge) | B — LLM structured reasoning + deterministic control | C — B + model routing + explicit fallbacks (**recommended**) |
|---|---|---|---|
| Classification quality | BART is a respectable zero-shot baseline (one 2026 study calls BART-MNLI more stable than larger generative models zero-shot [1]), but it only sees 12 short labels with no descriptions or context | LLM sees category descriptions and the conversation; likely better on nuance (**must be measured**) | Same as B, with a cheap model where it's sufficient |
| Structured-output reliability | Prompt-parsed JSON; silent `{}` on failure | Native JSON-schema mode + Pydantic validation + retry | Same + a fallback model/template on failure |
| Latency | BART on CPU in-process (blocks event loop) + 2–3 LLM calls/turn | ~2 LLM calls/turn | 1 cheap + 1 small call/turn; safety check can run in parallel |
| Cost | Low tokens; heavy image (torch) and RAM | Tokens only | Lowest $/session for equal quality; slim image |
| Privacy | BART local (good); LLM sees redacted text | LLM sees redacted text | Same; optional local model for redaction (P2) |
| Reproducibility | Poor (T=1.0) | Good (T=0, versioned prompts, cached eval runs) | Good |
| Ease of evaluation | Hard: no persisted decisions | Easy: every decision is a typed record | Easy, plus per-route metrics |
| Integration complexity | Two model runtimes + LangChain + torch | One provider SDK | One SDK + thin router (~150 LOC) |

[1] arXiv 2606.04274 "Long Live Fine-Tuning…" — https://arxiv.org/pdf/2606.04274. See also Bucher & Martini 2024, https://arxiv.org/abs/2406.08660 (fine-tuned small models beat zero-shot LLMs), and LREC-COLING 2024, https://aclanthology.org/2024.lrec-main.1299.pdf (small models competitive zero-shot).

**Why C wins over A:** it is not "LLMs are better". It's that C makes every decision **bounded, typed, persisted and measurable**, and lets the eval decide which model does which job. BART stays in the Phase 3 benchmark as the baseline to beat. If it wins triage on Miraat's labelled set, it stays in the pipeline, behind the same `EvidenceExtractor` interface (and then it's worth running it in a background thread with a lighter ONNX export).

## 5. Recommended target architecture

```mermaid
flowchart TD
  IN[POST /api/sessions/:id/turns] --> V[validate + rate limit]
  V --> LOAD[load session from DB, version check]
  LOAD --> RED[redact PII once]
  RED --> SG{{Safety gate: keyword/regex + LLM RiskAssessment}}
  SG -- risk / gate error --> CR[CRISIS state: fixed response + helplines; routing locked]
  SG -- clear --> EX[Evidence extractor: TurnEvidence JSON, T=0]
  EX -- invalid after 1 retry --> FB[fallback: no-evidence update + templated question]
  EX --> BU[Belief update — pure function]
  BU --> POL{Policy / state machine}
  POL -- confident & margin --> INST[INSTRUMENT: registry questionnaire]
  POL -- max turns, top-2 close --> CHOICE[offer top-2 instruments]
  POL -- off-topic / no category --> OOS[OUT_OF_SCOPE: signpost]
  POL -- continue --> PT[choose probe target: top-2 pair + dimension]
  PT --> QG[Question writer LLM: {question, probe_dimension}]
  QG --> PC{post-checks: length, no diagnosis terms, no PII echo}
  PC -- fail --> TQ[templated question for pair]
  PC -- ok --> OUT
  TQ --> OUT[persist turn + decisions; emit trace; respond]
  INST --> SCORE[deterministic scoring + item-level safety rules e.g. PHQ-9 item 9]
  SCORE --> REP[templated report + optional grounded reflection]
```

### 5.1 State machine

```mermaid
stateDiagram-v2
  [*] --> consent
  consent --> intake: consent recorded (server)
  intake --> refine: first text, safety clear
  refine --> refine: turn < MAX_TURNS, not confident
  refine --> instrument: top1 >= TAU and top1 - top2 >= DELTA
  refine --> instrument: MAX_TURNS, user picks top-2 option
  refine --> out_of_scope: off-topic x2 or top1 not covered
  instrument --> report: all items answered, scored
  intake --> crisis
  refine --> crisis
  instrument --> crisis: risk item positive / safety gate
  crisis --> [*]
  report --> [*]
  out_of_scope --> [*]
  consent --> abandoned: TTL
  refine --> abandoned: TTL
```

Transitions are a table in code (`domain/state_machine.py`). Any transition not in the table raises an error. Every transition is persisted with its reason.

### 5.2 Structured-output schemas (Pydantic v2; sent as native JSON schema to the provider)

```python
class RiskAssessment(BaseModel):
    level: Literal["none", "possible", "imminent"]
    evidence_span: str | None      # verbatim substring of redacted input, verified post-hoc
    prompt_version: str

class CategoryEvidence(BaseModel):
    category: CategoryId           # Enum from registry — unknown values fail validation
    support: float = Field(ge=-1, le=1)   # -1 contradicts, 0 none, +1 strongly supports
    quote: str | None              # must be a substring of the user's turn (checked)

class TurnEvidence(BaseModel):
    evidence: list[CategoryEvidence]
    off_topic: bool
    ambiguous: bool

class QuestionDraft(BaseModel):
    question: str = Field(max_length=280)
    probe_dimension: ProbeDimension  # Enum: duration, triggers, physical, social, mood, ...
```

**Validation policy:**
- Parse → Pydantic validate → semantic checks (quotes are substrings, categories are in the active candidate set).
- One retry with the error message, then fallback.
- Every outcome (ok / retried / fallback) is a recorded metric.

### 5.3 Belief update (deterministic)

- Maintain log-odds `ℓ_k` for every covered category (not just the top 3), starting from a uniform prior or a prior from the first-turn evidence.
- Per turn: `ℓ_k += EVIDENCE_WEIGHT · support_k`. Clip `ℓ` to `±LOGODDS_CLIP`. Constants in `CONVENTIONS.md` §4. Softmax gives `p_k`.
- `ambiguous` multiplies the weight by `AMBIGUOUS_FACTOR`; `off_topic` applies no update and increments the off-topic counter.
- **Stop rule:** `p_top ≥ TAU` **and** `p_top − p_second ≥ DELTA`, **or** `turn ≥ MAX_TURNS`. Values in `CONVENTIONS.md` §4.
- Properties to test (Hypothesis):
  - probabilities sum to 1, with no NaN or inf;
  - zero evidence means no change;
  - positive support for k never lowers `p_k`;
  - order-independence within a turn.

This is "Bayesian-style", not a calibrated likelihood model. The docs will say so. Calibration (reliability diagram of `p_top` vs. correctness on the eval set) is a Phase 3 metric.

### 5.4 Categories and instruments (after D1)

Routes are listed below. The full id lists and band tables are in `CONVENTIONS.md` §2–3. Each instrument is a versioned registry entry (`backend/app/instruments/data/<instrument_id>.yaml` with source citation, licence note, items, option→score map, scoring rule, bands, safety items):

| Category (internal id) | Instrument | Notes |
|---|---|---|
| `depression` | PHQ-9 | Item 9 > 0 → crisis-resources panel, regardless of total |
| `anxiety` | GAD-7 | |
| `trauma` | PCL-5 | Present as a symptom checklist; the band language is "may warrant further assessment" |
| `alcohol` | AUDIT | Correct item 9/10 scoring (0/2/4) |
| `drug_use` | DAST-10 | Correct reverse-scored item 3, bands 0/1–2/3–5/6–8/9–10 |
| `suicidality` | **No questionnaire.** Always routes to `crisis` | |
| Not-covered ids (`bipolar`, `social_anxiety`, `ocd`, `eating`, `psychosis`, `personality`, `neurodevelopmental`, `impulse_control`) | none | `out_of_scope` with signposting. The evidence extractor still scores these so they can win and exit. |

PHQ-9/GAD-7 are free to reproduce per the PHQ developers' statement (secondary confirmation via Joint Commission/Utah materials; **verify against the primary site at implementation time**). C-SSRS is free for community/healthcare use [https://cssrs.columbia.edu/the-columbia-scale-c-ssrs/cssrs-for-communities-and-healthcare/], but it is designed to be asked by a trained person, so Miraat doesn't administer it.

### 5.5 Model routing

| Call | Default tier | Why | Fallback |
|---|---|---|---|
| `RiskAssessment` | cheap/fast (Gemini Flash-Lite class) | Short input; run in parallel with extraction | Gate error → **fail safe**: show resources banner; continue with deterministic flow only |
| `TurnEvidence` | cheap/fast | Classification-like; benchmarked vs. BART and a stronger model | Retry → stronger model → no-evidence update |
| `QuestionDraft` | small/fast; stronger only if eval shows quality gap | Wording quality matters, but it's bounded | Templated question per category pair |
| Report reflection | small/fast, optional | Cosmetic | Omit the section |

- **Provider abstraction:** a `LLMClient` protocol, `generate_structured(schema, messages, model, timeout) -> (obj, usage)`, implemented first for Gemini (google-genai SDK, native `response_schema`).
- A second provider adapter is written **only if** the Phase 3 comparison needs it.
- LangChain is removed; it adds no value for four typed calls.
- Exact model ids and prices are confirmed at implementation time. Google's pricing page lists Gemini 3.x Flash-Lite tiers and a scheduled change on 2027-01-01 (https://ai.google.dev/gemini-api/docs/pricing, accessed 2026-12-04).

### 5.6 Reliability

- Per-call timeouts: risk 4 s, extraction 6 s, question 6 s. Total turn budget 12 s.
- Retry: one retry on 5xx/429 with jitter; no retry on validation errors (re-prompt instead).
- Idempotency key per turn (client-generated UUID) so a double submit doesn't double-apply evidence.
- Optimistic concurrency on session `version`.
- Session recovery: the session id in an HttpOnly cookie; `GET /api/sessions/current` restores the transcript and state.
- Replay: persisted `decisions` rows allow re-running a session against a new prompt or model offline (also powers evals).

### 5.7 Persistence (decision log)

`decisions(id, session_id, turn_no, stage, model, prompt_version, input_hash, output_json, valid, retries, fallback_used, latency_ms, tokens_in, tokens_out, cost_usd, created_at)`

Belief snapshots are stored per turn. Raw text lives only in the encrypted `turns` table.

## 6. Capability themes — verdicts

| Theme | Verdict | Reasoning |
|---|---|---|
| **1. Production RAG** | **Not in v1.** Use a deterministic, versioned registry instead. | Miraat's "knowledge" is a small fixed set of instruments, cut-offs and helplines that must be reproduced **exactly**. Retrieval adds nondeterminism with no benefit. Generated text that needs facts (report next-steps) uses templates keyed by instrument + band. A legitimate future RAG use: a "learn more" panel citing NHS/NIMH pages for the user's band. Revisit only if that content grows past what templates can hold. |
| **2. Local / small models** | **P2 benchmark only.** | The real candidate is privacy-preserving pre-processing (PII redaction or risk pre-screen) via Ollama. Worth one measured comparison (validity, latency, RAM) against spaCy and the hosted model. The demo host has no GPU, so a local LLM in production would add cost and latency. |
| **3. Observability + evaluation** | **Core (P1).** | Directly addresses the biggest market gap. See `EVALUATION_AND_OBSERVABILITY.md`. |
| **4. Fine-tuning** | **Postponed.** | None of the 4 conditions hold yet: no measured failure, no dataset, no metric, no cost case. If Phase 3 shows extraction failures that prompting can't fix, a small classifier (e.g. ModernBERT/DeBERTa fine-tuned on ≥300 reviewed synthetic examples) is the candidate, not LLM SFT. |
| **5. Real-time / resilient** | **Partial.** | Token streaming has little value: the visible output is a single short question, and the latency is in classification. Instead, use **SSE stage events** ("checking safety… understanding… writing next question") for perceived latency, plus timeouts, retries, idempotency, resumable sessions and replay. WebSockets aren't needed. |

## 7. Trade-offs accepted

- More code in the domain layer (state machine, belief math, registry) in exchange for testability and auditability.
- Two LLM calls per turn instead of one combined call. The risk check stays independent so a parsing failure in extraction can't suppress a crisis signal.
- Narrower coverage (6 routes instead of 16) in exchange for correctness and defensibility.
- Templated report text is less "magical", but it is accurate and reviewable.
