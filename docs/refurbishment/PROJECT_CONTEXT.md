# Miraat AI — Project Context

> Audience: any engineer or coding agent working on the third refurbishment. Read this first, then `STATUS.md`, then the step file in `phases/` you are implementing. Exact names and values are in `CONVENTIONS.md`.
> Written 2026-12-04 from a full read of the repository at commit `60f77e4`.

## 1. What Miraat is

Miraat is an **adaptive mental-health self-screening web application**. A user describes in free text how they have been feeling. A short conversation then narrows a set of broad mental-health categories down to one, and the user takes the matching **validated self-report questionnaire** (e.g. PHQ-9 for depressive symptoms, GAD-7 for anxiety symptoms). The questionnaire is scored deterministically, and the user gets a summary with next steps and helpline information.

Miraat is **a screening and signposting tool, not a diagnostic system**. It must never present a diagnosis, never present LLM output as clinical judgement, and never claim clinical validity it has not demonstrated.

## 2. Who it serves

| Audience | Need |
|---|---|
| Adults self-screening (primary end user) | A calm, private, low-friction way to find out which standard questionnaire fits their experience, and what their score means. |
| Hiring managers / interviewers (primary *demo* audience) | Evidence that the author can design, evaluate, ship and operate an AI product responsibly. |
| The author | A portfolio project that complements professional backend/fintech experience with applied-AI depth. |

The public demo will run on **synthetic data**. No real user conversations are to be exposed or retained beyond the demo purge window.

## 3. Current architecture (as found, v2)

- **Backend:** FastAPI monolith (`backend/main.py`, 638 lines) plus a "Phase 2" layer under `backend/app/` (api → logic → services).
- **Frontend:** Jinja2 templates + HTMX 1.9 + Tailwind 3 (compiled `output.css` committed) + a 1,241-line hand-written `custom-styles.css` + vanilla JS that reads auth from `localStorage`.
- **Database:** PostgreSQL 15 via SQLAlchemy 2 `create_all` (no migrations). Two tables: `user_info` and `test_history`.
- **AI:**
  - `facebook/bart-large-mnli` zero-shot classifier for initial triage (`app/services/triage_service.py`).
  - Gemini 2.5 Flash via LangChain for answer evaluation, question generation and report prose (`app/services/conversation_service.py`, `report_service.py`).
  - Gemini 2.0 Flash via `google.generativeai` in the legacy paths.
- **Privacy/safety:**
  - spaCy `en_core_web_sm` + regex PII redaction (`app/privacy/redaction.py`).
  - 12-phrase crisis keyword list (`app/safety/checker.py`).
  - Fernet encryption of stored history (`app/services/security_service.py`).
- **Infra:** `docker-compose.yml` (backend + Postgres + a Node Tailwind watcher). Not deployed anywhere.

The full verified inventory, with code references, is in `REPOSITORY_AUDIT.md`.

### The conversation funnel today

`priming` (1 probing question) → BART triage over 12 categories (top 3 kept) → `refining_broad` (LLM judge picks a winner per answer; multiplicative belief update; stop at ≥ 0.90) → `refining_sub` (same, over subcategories) → `assessing` (questionnaire) → `complete` (score + 3 LLM-written report sections + DB save).

## 4. Existing capabilities vs. limitations

| Works | Limited or broken (see audit) |
|---|---|
| End-to-end flow from free text to questionnaire to report | Questionnaire scoring is wrong for most instruments (off-by-one, key-type bugs) |
| BART + LLM funnel narrows categories | No turn cap, no "none of these" exit, belief update is ad-hoc, LLM at temperature 1.0 |
| PII redaction before LLM calls | Crisis check only on the first message; it shows an error rather than help |
| Encrypted history + PDF download | History API has no authentication (IDOR: list, download, delete anyone's data) |
| Consent modal | Session state is held in, and trusted from, the browser |
| | No evaluation, tracing, cost/latency measurement, CI or deployment |
| | README states metrics that nothing in the repo supports |

## 5. The author

- ~20 months professional experience, fintech + AI-powered backend systems.
- **Already demonstrated at work:**
  - Multi-tenant microservices for loan recovery.
  - Multi-channel engagement (voice, WhatsApp, email).
  - Agent routing (rules → small models → LLMs).
  - Async workflows with Inngest and Kafka.
  - Two-way HubSpot integration.
  - RAG over financial documents (LangChain, BAML, OCR).
  - PostgreSQL, Docker, GCP/AWS, Prometheus/Grafana/Loki.
- **Target roles (2027):** Applied AI Engineer, AI/LLM Engineer, Backend Engineer on AI products, Forward Deployed Engineer, AI Product Engineer.
- **What Miraat must add, not repeat:**
  - Rigorous LLM evaluation.
  - Safety engineering in a sensitive domain.
  - Structured-output pipeline design.
  - Model selection backed by data.
  - AI observability.
  - Product-quality UX.
  - A real public deployment.

## 6. Purpose of this refurbishment

Turn Miraat from an unevaluated prototype with correctness and security defects into a **polished, reliable, measurably evaluated, publicly demonstrable AI product**, without inflating it with technologies it doesn't need.

## 7. Constraints and principles

1. **The LLM assists; it does not control.** State transitions, belief updates, scoring, crisis handling and stopping rules are deterministic code. LLM calls are bounded, schema-validated, versioned and have fallbacks.
2. **Safety is a requirement.** The crisis gate runs on every turn, fails safe, and does not depend on the LLM being available.
3. **Validated instruments are not edited.** Wording, response options, scoring and cut-offs come from the instrument's published source, stored in a versioned registry with citation and licence note.
4. **No clinical claims.** Technical safety tests are not clinical validation, and the docs and UI must say so.
5. **Measure before claiming.** Every number in the README or on the resume must trace to a reproducible eval run or production metric.
6. **One developer, low cost.** No Kubernetes, Kafka, Redis, microservices or vector DB unless a measured requirement appears. Target ≤ ~$15/month hosting.
7. **Privacy by default.** Redact before any third-party call, encrypt at rest, short retention, synthetic data in the demo, user-initiated deletion.

## 8. Glossary of target session states (canonical list: `CONVENTIONS.md` §1)

| State | Meaning |
|---|---|
| `consent` | Session created; consent not yet recorded server-side |
| `intake` | First free-text description collected |
| `refine` | Adaptive questioning to separate the top candidate categories |
| `instrument` | Validated questionnaire in progress |
| `report` | Deterministic score + templated report shown |
| `crisis` | Risk detected; fixed crisis response; questionnaire routing locked |
| `out_of_scope` | Experience doesn't match a covered instrument; signpost to a professional |
| `abandoned` | Timed out / user left; purged per retention policy |

## 9. Document map

| Document | Use it when |
|---|---|
| `CONVENTIONS.md` | You need an exact name, id, constant, path or env var |
| `STATUS.md` | You need to know what is done and what is next |
| `phases/` | You are implementing a step |
| `REPOSITORY_AUDIT.md` | You need to know what exists and what is broken, with file references |
| `AI_ARCHITECTURE_REVIEW.md` | Implementing the AI pipeline |
| `EVALUATION_AND_OBSERVABILITY.md` | Building the eval set, harness, traces |
| `SECURITY_AND_SAFETY.md` | Anything touching data, auth, crisis handling |
| `UI_UX_AUDIT.md` | Frontend work |
| `DEPLOYMENT_PLAN.md` | Infra and hosting |
| `DECISIONS.md` | Before changing an architectural choice |
| `PLAN.md` | The phase-by-phase implementation plan |
| `MARKET_RESEARCH.md`, `RESUME_AND_CAREER_GAP_ANALYSIS.md` | Why the scope is what it is |
| `plot.md` | One-page narrative of the project's trajectory |
