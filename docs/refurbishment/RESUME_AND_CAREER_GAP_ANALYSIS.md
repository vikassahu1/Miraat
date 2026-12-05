# Resume & Career Gap Analysis

> Baseline: the Miraat description and professional summary you provided in the refurbishment brief. The resume file itself was not available. **Nothing in the "target" sections is an achievement yet.**

## 1. What the current Miraat entry communicates

As described:
- adaptive mental-health screening;
- FastAPI, HTMX, PostgreSQL, Gemini, BART zero-shot;
- iterative belief-state engine;
- adaptive question selection;
- LLM answer evaluation;
- spaCy PII redaction;
- crisis keyword detection;
- Fernet encryption;
- Docker Compose;
- "narrows 13 categories into targeted questionnaires such as PHQ-9 and GAD-7 within ~5–7 turns".

**What a reader infers:** "Built an LLM app with several components and some privacy awareness."

## 2. Weaknesses

1. **Unverifiable or inaccurate claims.**
   - 12 categories, not 13.
   - "5–7 turns" was never measured.
   - The README adds "75% fewer questions", ">95% PII detection", "0 false negatives" and "AES-256", none of which is supported (`REPOSITORY_AUDIT.md` §9).
   - A technical interviewer who opens the repo finds this within minutes, and it costs more credibility than the project earns.
2. **It lists components, not outcomes.** No accuracy, latency, cost, reliability or user-facing result.
3. **No evidence it works correctly.** The questionnaire scoring is wrong, and there are no tests or evals.
4. **Not shipped.** No URL.
5. **Safety claims are thin.** A keyword list is described as crisis detection.
6. It **repeats skills** you already prove at work (FastAPI, Postgres, Docker) and doesn't show what is missing (evaluation, AI observability, model-selection evidence, product polish).

## 3. Skill matrix

| Skill / capability | Current evidence | Gap | Proposed Miraat improvement | Evidence after implementation |
|---|---|---|---|---|
| LLM application architecture | Work: agent routing, RAG; Miraat v2 (LLM-led funnel) | No bounded, explicit-state design shown publicly | Deterministic state machine + bounded LLM roles (`AI_ARCHITECTURE_REVIEW.md` §5) | ADR + diagrams + transition tests |
| Structured generation | Work: BAML | Not shown with validation, retry and fallback metrics | Native-schema outputs + Pydantic + semantic checks + fallbacks | Schema-validity and fallback rate in the eval report |
| Model selection / routing | Work: rules → small model → LLM | No **data-driven** comparison | BART vs. cheap vs. strong LLM benchmark; router by task | Comparison table (accuracy, $/session, p95) |
| **Evaluation frameworks** | None | **Largest gap** (most frequent market requirement) | Golden synthetic set + red-team + calibrated judge + CI gates | Published eval report; CI gate history |
| **AI observability** | Work: Prometheus/Grafana/Loki (non-LLM) | LLM traces, prompt versions, cost | Langfuse traces per stage; decision log | Trace screenshots; cost per session |
| Safety / guardrails | Keyword list | Defence in depth, fail-safe design, red-team | Two-layer safety gate, item rules, crisis UX, injection tests | Crisis recall on test set; red-team pass rate |
| Cost & latency optimisation | None public | Budgets, measurement | Per-stage budgets, cheap-tier routing, slim image | Before/after p95 and $/session |
| Streaming / real-time | None | Perceived latency UX | SSE stage events, resumable sessions | Demo + E2E |
| Async processing | **Strong at work** (Inngest, Kafka) | None | Don't add queues to Miraat | — |
| Production deployment | Work: GCP/AWS, Docker | Not public | Fly/Railway + Neon + Vercel, CD, health checks, backups | Live URL; runbook; restore drill |
| CI/CD & testing | Unknown publicly | Miraat has none | Unit/property/API/E2E + eval replay in CI | Green badge; coverage of domain layer |
| Security & privacy | Fernet, redaction | AuthZ bugs, retention | Server sessions, authZ matrix tests, retention + delete-my-data | Security doc + tests |
| Frontend / product UX | Weak (current UI) | Polished, accessible product | Next.js design system, a11y CI | Lighthouse/axe scores; before/after screenshots |
| Agentic workflows | Work: agent routing | — | **Not** turning Miraat into an "agent". A controlled workflow is the point. | ADR explaining why |
| RAG | **Strong at work** | — | Not added (no product need) | ADR explaining why |
| Fine-tuning | None | Specialised | Postponed unless the eval shows a need | — |
| Customer/FDE communication | Work: ops collaboration | Public artefacts | ADRs, eval report, demo video, honest README | The docs themselves |

## 4. Measurable outcomes to collect during implementation

Collect each for **v2 (baseline, Phase 0)** and **v3 (after)**, on the same frozen test split:

- Triage top-1 accuracy, macro-F1, out-of-scope precision/recall (n = …).
- Crisis recall and false-positive rate (n = …); red-team pass rate.
- Median and p90 turns to decision.
- Schema first-try validity; fallback rate.
- p50/p95 latency per turn and per stage.
- $/session (and tokens/session).
- Questionnaire scoring: golden tests passing (before: expected failures documented).
- Container image size; cold start time.
- Lighthouse a11y/perf scores; E2E count.
- Production: sessions served in the demo, uptime %, error rate (only if non-trivial and honest).

## 5. Proposed future resume entry — TARGET (fill in from real results only)

> **Miraat — LLM-assisted mental-health screening (live: `<url>`, code: `<repo>`)**
> - Re-architected an LLM-led conversational funnel into a deterministic state machine with bounded, schema-validated LLM roles (risk check, evidence extraction, question wording), with versioned prompts and fallbacks for every call; `[X]%` first-try schema validity, `[Y]%` fallback rate.
> - Built an evaluation harness (`[N]` reviewed synthetic cases + `[M]` red-team cases, calibrated LLM judge κ=`[k]`) gating CI; selected models from a BART vs. LLM benchmark, improving triage top-1 accuracy from `[a]%` to `[b]%` at `$[c]`/session.
> - Designed a two-layer, fail-safe crisis gate (rules + LLM) evaluated at `[r]%` recall on `[n]` crisis cases; fixed and golden-tested validated questionnaire scoring (PHQ-9, GAD-7, PCL-5, AUDIT, DAST-10).
> - Shipped a Next.js + FastAPI product on Fly.io/Neon/Vercel with Langfuse tracing, CI/CD and WCAG 2.2 AA checks; p95 turn latency `[t]` s, ~`$[m]`/month hosting.

Use only numbers produced by committed eval reports or production metrics. If a number is unflattering, report the honest one and explain the trade-off in interviews. That reads as stronger than an inflated one.

## 6. Portfolio positioning

- **One-liner:** "A small, safety-critical LLM product, built the way I'd build one at work: bounded model roles, measured with evals, traced in production, and shipped."
- **Lead with:** the eval report and the debug panel in the live demo, not the tech list.
- **Complement, don't repeat:** your job shows distributed systems, integrations and RAG. Miraat shows evaluation, safety, model selection and product UX.

## 7. Interview discussion points

1. Why the LLM no longer controls the funnel, and the failure modes of v2 (single-winner verdict at T=1.0, no abstain, unbounded loop).
2. The belief update: what it is (log-odds accumulation), what it isn't (calibrated likelihoods), and how you measured calibration.
3. How the synthetic eval set was built, its biases, and why there is no real user data.
4. Judge calibration: how you knew the LLM judge was trustworthy enough.
5. The BART vs. LLM result and why you kept or removed BART.
6. Crisis gate design: fail-safe behaviour when the provider is down; why the crisis copy is never generated.
7. Finding and fixing the scoring bugs: what testing would have caught them, and what that taught you.
8. The IDOR in v2 and the server-side session redesign.
9. Cost: $/session, routing and the daily spend cap.
10. What you would do with real clinical partners: validation study, IRB, clinician review. Be clear about what you can't claim.
