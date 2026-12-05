# Miraat v3 — Master Implementation Plan

> **How to use this plan.** The unit of work is a **step**, not a phase. Each step has its own self-contained file in `phases/` (see `phases/README.md`) and is built on its own branch. This document is the overview: why each phase exists, its exit gate, and which steps belong to it.
> Names, ids and constants come from `CONVENTIONS.md`. If this document and `CONVENTIONS.md` disagree, `CONVENTIONS.md` wins.
> Effort assumes one developer at ~20 h/week. A "week" means ~20 focused hours.

## 1. Vision

Miraat v3 is a small, safety-critical LLM product that helps an adult find and complete the right validated mental-health screening questionnaire. It is built so that every AI decision is bounded, measured and explainable, and it runs publicly at a cost an individual can sustain.

## 2. Final product scope (v3.0)

**In scope:**
- Anonymous check-in.
- Server-recorded consent.
- Adaptive clarifying conversation (≤ 6 turns).
- Safety gate on every turn.
- Crisis path.
- Routes: PHQ-9, GAD-7, PCL-5, AUDIT, DAST-10. No well-being route in v3.0 (see `CONVENTIONS.md` §2).
- Out-of-scope signposting.
- One-question-at-a-time questionnaire.
- Templated results.
- PDF.
- Optional account with history and delete-my-data.
- Helplines page; About/How it works.
- Demo mode with personas and a debug panel.
- Evaluation harness and report.
- Langfuse tracing.
- CI/CD; public deployment.

**Out of scope (v3.0):**
- Help chat; multilingual UI; voice.
- Clinician dashboard; EHR integration.
- Fine-tuning; vector RAG; local LLM in production; mobile app.

## 3. Target architecture (summary)

`AI_ARCHITECTURE_REVIEW.md` §5 describes the design. `CONVENTIONS.md` §8 (folder layout) and §9 (API paths) are the exact names.

```
frontend/ (Next.js)  ──/api rewrite──▶  backend/ (FastAPI)
backend/app/
  api/            routers: sessions, turns, questionnaire, results, me, auth, health; SSE stream
  domain/         state_machine.py, belief.py, policy.py, models.py (pure, no I/O)
  safety/         rules.yaml, rules.py, gate.py
  llm/            client.py (protocol), gemini.py, prompts/*.md, schemas.py, router.py, pricing.py, replay.py
  instruments/    registry.py, scoring.py, data/*.yaml (+ citations, licence notes)
  reports/        templates/*.md.j2, render.py, pdf.py
  persistence/    db.py, models.py (SQLAlchemy), repositories.py, crypto.py (MultiFernet)
  privacy/        redaction.py
  observability/  tracing.py (Langfuse), logging.py (structlog), metrics.py
  jobs/           purge.py
  settings.py, main.py (app factory only)
backend/alembic/  migrations
evals/            datasets/, simulator.py, run.py, judges/, metrics.py, reports/
```

**Data model (new):**
- `users(id uuid, email unique, password_hash, created_at)`
- `sessions(id uuid, user_id null, state, version, consent_version, consented_at, turn_count, belief jsonb, final_category, created_at, updated_at, expires_at)`
- `turns(id, session_id, turn_no, role, content_enc, key_id, created_at)`
- `decisions(...)` (see AI review §5.7)
- `questionnaire_responses(session_id, instrument_id, instrument_version, item_id, value, answered_at)`
- `results(id, session_id, user_id null, instrument_id, instrument_version, score, band, safety_flags jsonb, report_enc, created_at)`

**API (v1, JSON):**
- `POST /api/sessions`
- `POST /api/sessions/{id}/consent`
- `POST /api/sessions/{id}/turns` (idempotency key)
- `GET /api/sessions/{id}/events` (SSE stage events)
- `GET /api/sessions/current`
- `GET /api/sessions/{id}/questionnaire`
- `PUT /api/sessions/{id}/questionnaire/items/{item_id}`
- `POST /api/sessions/{id}/questionnaire/submit`
- `GET /api/results/{id}`, `GET /api/results/{id}/pdf`
- `POST /api/auth/signup|login|logout`
- `GET /api/me/results`, `DELETE /api/me/results/{id}`, `DELETE /api/me`, `GET /api/me/export`
- `GET /api/helplines`
- `/healthz`, `/readyz`

---

## Phase 0 — Baseline and safety triage (P0) · ~1 week

**Steps:** 0.1, 0.2, 0.3 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** freeze what v2 does, measure it, prove the critical bugs with tests, and stop the README making false claims.

**Tasks:**
- Run v2 locally (Python 3.12 via `uv`, Postgres via compose, Gemini key). Capture desktop (1440×900) and mobile (390×844) screenshots of every screen and state, including the crisis-on-turn-1 error, into `docs/refurbishment/screenshots/before/`. Note runtime issues found.
- Add hermetic **characterisation tests** in `backend/tests/characterisation/` (import only `test_inference`, no app). Mark them `xfail(strict=True)` against **published** values:
  - PHQ-9 all-zero = 0 / all-max = 27;
  - GAD-7 max = 21;
  - AUDIT with string keys;
  - MSI-BPD;
  - DAST-10 bands;
  - one test per instrument.
- Write a script `scripts/baseline_run.py` that drives 20 synthetic openings (hand-written, covering 6 categories + 2 crisis + 2 off-topic) through v2's `respond_conversation` with a stubbed UI. Record turns to decision, final category, LLM call count, wall-clock per turn, and token usage if available. Save to `docs/refurbishment/baseline/v2_baseline.json` + `.md`.
- Confirm the IDOR and state tampering with two API tests (expected to pass against v2, demonstrating the vulnerability; later inverted).
- Edit `README.md`: remove unsupported metrics and "diagnostic" claims, and add a "Refurbishment in progress" note linking to these docs.
- Inventory: confirm the feature list in `REPOSITORY_AUDIT.md`; record any discrepancies found while running.

**Dependencies:** Gemini key, Docker.

**Acceptance criteria:**
- Screenshots committed.
- Characterisation tests exist and xfail as expected.
- Baseline JSON committed, with numbers.
- README contains no unverifiable metric.

**Skills demonstrated:** baseline-first engineering, characterisation testing.

**Exit gate:** baseline numbers recorded (they're needed for all before/after claims).

---

## Phase 1 — Foundations: structure, data, auth, instruments (P0) · ~2–2.5 weeks

**Steps:** 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** a clean, secure, testable backend skeleton with correct scoring, before any AI change.

**Tasks:**
- **Tooling:**
  - `uv` project, Python 3.12, `ruff`, `mypy` (strict on `domain/`, `instruments/`, `llm/`), `pytest`, `hypothesis`, `pre-commit`.
  - Remove `build/`, `egg-info`, `output.css` and unused dependencies (torch stays only until D4 is decided, as an optional extra `[bart]`).
- **Delete legacy** per D8. Keep the old templates in a `legacy/` branch tag `v2-final`, not in `main`.
- **Restructure** into the layout of §3; `main.py` becomes an app factory. `settings.py` with `pydantic-settings` (fail fast). `structlog` JSON logging with a processor that drops `content`/`text` keys (plus a test).
- **Persistence:** SQLAlchemy 2 models (§3), Alembic initial migration, `crypto.py` with MultiFernet (key id prefix; single base64). Repositories with explicit `user_id`/`session_id` scoping.
- **Sessions & auth (D2):**
  - Anonymous session cookie.
  - argon2id accounts; login rotates the session; claim the anonymous session on signup.
  - CSRF double-submit; `slowapi` rate limits.
  - Authz matrix tests (anon, A, B across every endpoint; others' ids → 404).
- **Instrument registry (D1):**
  - `instruments/data/{phq9,gad7,pcl5,audit,dast10}.yaml`: exact wording, option labels → scores, scoring rule (sum, reverse items, special items), bands, safety items, source URL, licence note, version.
  - `scoring.py` is generic, plus special-case hooks (AUDIT items 9–10; DAST-10 item 3 reverse).
  - Verify wording and bands against primary sources and record the URL and access date in each YAML.
- **Golden tests:** per instrument, min, max, every band boundary ±1, reverse items, and missing-item rejection. The Phase 0 xfail tests are rewritten against the registry and must pass.
- **State machine skeleton** (`domain/state_machine.py`): states and allowed transitions table; transition tests (allowed and forbidden). No LLM yet: stub the extractor with a deterministic fake.
- **JSON API v1** endpoints for sessions/consent/questionnaire/results/me/auth/health with Pydantic request/response models. OpenAPI schema exported to `backend/openapi.json` in CI.
- **CI** (GitHub Actions): lint, type-check, tests with a Postgres service, `pip-audit`, OpenAPI drift check.
- **Retention job** `jobs/purge.py` + tests (TTL per `SECURITY_AND_SAFETY.md` §3.3).

**Dependencies:** Phase 0. Open question O1 (well-being licence).

**Acceptance criteria:**
- All golden tests pass.
- Authz matrix passes.
- A client can't set state, category or score (tests).
- No raw user text in logs (test).
- `alembic upgrade head` works on an empty DB.
- CI green.

**Skills demonstrated:** secure API design, data modelling, migrations, correctness testing.

**Exit gate:** questionnaire flow works end-to-end through the JSON API with a stub conversation.

---

## Phase 2 — AI pipeline (P0/P1) · ~2.5 weeks

**Steps:** 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** implement the bounded hybrid pipeline with safety, structure, fallbacks and tracing.

**Tasks:**
- `llm/client.py`:
  - `LLMClient` protocol: `generate_structured(schema, messages, *, model, timeout, prompt_id)` → `(obj, Usage)`.
  - Gemini implementation using the `google-genai` SDK with native response schema.
  - `ReplayCache` wrapper; `FakeLLMClient` for tests.
  - Remove LangChain.
- `llm/prompts/*.md` with front-matter (`id`, `version`, `model_tier`); a loader; the prompt hash is recorded.
- **Safety gate:**
  - `safety/rules.yaml` + matcher (normalisation, negation flagging) + tests per rule.
  - LLM `RiskAssessment`; parallel execution with extraction (`asyncio.gather`).
  - Fail-safe policy on error or timeout.
  - Crisis state + fixed copy + `helplines.yaml` (verified numbers with source and date).
- **Evidence extraction:**
  - `TurnEvidence` schema; semantic validation (categories in the registry enum, quotes are substrings).
  - One corrective retry, then fallback.
  - Covers covered + not-covered categories.
- **Belief update** `domain/belief.py` (log-odds, clip, softmax, ambiguity/off-topic rules) + Hypothesis property tests.
- **Policy** `domain/policy.py`:
  - stop rule using `TAU`, `DELTA` and `MAX_TURNS` from `CONVENTIONS.md` §4;
  - top-2 choice at the cap;
  - out-of-scope after 2 off-topic turns or a not-covered winner;
  - probe-target selection (top-2 pair + probe dimension from a small table per pair).
- **Question writer:** `QuestionDraft` schema; post-checks; templated fallback per pair (`instruments/data/fallback_questions.yaml`).
- **Report:** templates per instrument/band; optional reflection with groundedness check; PHQ-9 item 9 rule; PDF from stored data (`reportlab`, single implementation).
- **Reliability:** per-call timeouts, a retry policy (`tenacity`) for 429/5xx, idempotency keys on turns, optimistic locking on `sessions.version`, `GET /api/sessions/current` for recovery.
- **SSE** `GET /api/sessions/{id}/events`: emits stage events for the in-flight turn (`safety`, `understanding`, `writing`, `done`, `error`).
- **Decision log** rows per LLM call + belief snapshots; `pricing.py`; cost per call.
- **Langfuse** tracing per `EVALUATION_AND_OBSERVABILITY.md` §5, with masking. Sentry wired up.
- **Failure-injection tests:** timeout, 429, malformed JSON, provider down. Assert the crisis path and fallbacks work and the user sees a friendly message.
- **Budget guards:** input length, per-session token cap, global daily spend cap → template-only mode.

**Dependencies:** Phase 1 API and state machine.

**Acceptance criteria:**
- Every state transition covered by tests.
- Provider-down simulation passes.
- Crisis is detected on turns 1, 3 and in a questionnaire item, in tests.
- Traces visible in Langfuse for a local session.
- No LLM call without a prompt version and a schema.

**Skills demonstrated:** structured generation, guardrails, model routing, resilience, AI observability.

**Exit gate:** API contract frozen (tag `api-v1`), so the frontend can start.

---

## Phase 3 — Evaluation (P1) · ~1.5–2 weeks (dataset work can start during Phase 2)

**Steps:** 3.1, 3.2, 3.3 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** prove quality and safety with numbers; decide D4.

**Tasks:**
- Write 200 case specs + 60 red-team cases (`EVALUATION_AND_OBSERVABILITY.md` §2); split into dev/test; `DATASET_CARD.md`.
- Persona simulator with cached transcripts; human review of all specs and ≥ 50 transcripts (record reviewer/date).
- Harness `evals/run.py` + `metrics.py`; replay mode for CI; Langfuse dataset runs.
- Judge rubric for questions + calibration on 40 hand-labelled items; report agreement.
- **Benchmark:** v2 logic vs. BART+new policy vs. cheap LLM vs. strong LLM on the test split. Produce a table (accuracy, macro-F1, OOS P/R, crisis recall/FPR, turns, schema validity, p95, $/session).
- Decide D4; record it in `DECISIONS.md`; remove torch if BART is dropped.
- CI gates: replay eval on PR; crisis recall = 100% on test; scoring 100%; a regression threshold for accuracy.
- Write `docs/EVAL_REPORT.md` (method, dataset, results, limitations, "what this does not prove").

**Dependencies:** Phase 2 (pipeline), with 3.1–3.2 in parallel.

**Acceptance criteria:** an eval report with real numbers committed; CI gate active; D4 decided with evidence.

**Skills demonstrated:** evaluation design, LLM-judge calibration, model selection by data.

**Exit gate:** gates pass on the chosen configuration.

---

## Phase 4 — Frontend and UX (P0) · ~2.5–3 weeks (can start after Phase 2 exit; parallel to Phase 3)

**Steps:** 4.1, 4.2, 4.3, 4.4, 4.5, 4.6 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** a polished, accessible product UI per `UI_UX_AUDIT.md`.

**Tasks:**
- Scaffold `frontend/`:
  - Next.js (App Router, TS strict), Tailwind v4, shadcn/ui, Radix, TanStack Query, Lucide.
  - `openapi-typescript` client generated from `backend/openapi.json`.
  - Rewrites `/api/*` → backend.
  - ESLint, Prettier, Vitest.
- Design tokens + primitives + a `/design` page.
- Screens in order:
  - Landing → Start/Consent → Check-in conversation (StageProgress, Composer, StatusLine via SSE, WhyThisQuestion, InlineError retry, resume) → Crisis screen → Questionnaire (one per page, keyboard, autosave, review) → Results (ScoreCard, BandScale, actions) → Account → History → Helplines → About.
- Demo affordances: persona buttons; the `?debug=1` panel (belief bars, model, prompt version, latency, cost); demo banner.
- Accessibility pass (WCAG 2.2 AA checklist), reduced motion, 200% zoom.
- Playwright E2E (6 flows from `UI_UX_AUDIT.md` §8) + axe + Lighthouse CI.
- Delete the Jinja templates and static assets from the backend.

**Dependencies:** API tag `api-v1`.

**Acceptance criteria:**
- E2E green on mobile and desktop.
- axe: no serious or critical violations.
- Lighthouse a11y ≥ 95, perf ≥ 85 (mobile, landing + check-in).
- Before/after screenshots committed.

**Skills demonstrated:** product engineering, accessible UI, typed API consumption, streaming UX.

**Exit gate:** full flow usable on a phone with no dev assistance.

---

## Phase 5 — Deployment and public demo (P0) · ~1 week

**Steps:** 5.1, 5.2 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Objective:** live, monitored, recoverable, cheap. See `DEPLOYMENT_PLAN.md`.

**Tasks:**
- Production Dockerfile (multi-stage, non-root, healthcheck); measure image size and cold start.
- Neon DB; Fly.io app with secrets, release command (Alembic), health checks.
- Vercel project with rewrites; custom domain + HTTPS.
- GitHub Actions CD on `main` + post-deploy smoke test; protect `main`.
- Sentry, Langfuse, uptime monitor; verify end-to-end.
- Demo mode settings (purge 24 h, rate limits, spend cap); purge schedule.
- Backups: Neon PITR confirmed + a weekly dump Action; a restore drill documented in `docs/runbooks/`.
- Runbooks: deploy, rollback, rotate encryption key, incident (provider outage, spend spike).

**Dependencies:** Phases 2 and 4 (Phase 3 gates ideally green).

**Acceptance criteria:**
- Public URL works on mobile.
- `/readyz` is monitored.
- Rollback tested once.
- Restore drill done.
- Monthly cost estimate replaced with the first week's actuals.

**Skills demonstrated:** production deployment, operations, cost control.

**Exit gate:** a reviewer can complete the flow from the README link.

---

## Phase 6 — Portfolio and interview readiness (P1) · ~0.5–1 week

**Steps:** 6.1 (files in `phases/`). The task list below is a summary; the step files are the exact instructions.

**Tasks:**
- Rewrite the README:
  - what it is and isn't;
  - live link;
  - 90-second GIF;
  - architecture diagram;
  - eval headline numbers (linked to the report);
  - safety statement;
  - local dev in 3 commands.
- `docs/ARCHITECTURE.md` refresh (replace the root `ARCHITECTURE.md`), with the ADR index.
- A 3-minute demo video: problem → flow → debug panel → crisis path → eval report → trade-offs.
- Fill in the resume entry from `RESUME_AND_CAREER_GAP_ANALYSIS.md` §5 with measured numbers only.
- Interview prep notes (that doc §7) with links to code locations.

**Acceptance criteria:** every number in the README and resume traces to a committed report or production metric.

---

## P2 backlog (only after v3.0 ships)

| Item | Trigger to start |
|---|---|
| Ollama/local model benchmark for redaction or risk pre-screen | Curiosity or privacy requirement; publish the comparison |
| Hindi / Hinglish support | Eval shows Hinglish failures, and validated translations of the instruments are available |
| Scoped support chat with safety gate | Clear user need + eval suite for it |
| Fine-tuned small classifier for evidence extraction | Phase 3 shows systematic extraction errors that prompting can't fix |
| Neon branch per PR preview | PR volume justifies it |

## 4. Prioritisation summary

| Action | Items |
|---|---|
| **Remove** | Legacy endpoints, global chatbot, LangChain, html2pdf, unverified README claims, clinician/unlicensed/missing instruments, stock imagery, JWT-in-localStorage |
| **Retain** | FastAPI, Postgres, Gemini (behind an interface), spaCy+regex redaction (hardened), Fernet (as MultiFernet), the funnel *concept*, PHQ-9/GAD-7/PCL-5/AUDIT/DAST-10 data (re-verified) |
| **Redesign** | Belief update, stop rules, safety gate, report, session/auth model, DB schema, all UI |
| **Replace** | Client-held state → server sessions; HTMX/Jinja → Next.js (D3); prompt-parsed JSON → native schema; per-instrument scoring functions → registry |
| **Introduce** | State machine, decision log, eval harness + dataset, Langfuse, CI/CD, crisis UX, demo mode, deployment |
| **Postpone** | RAG, fine-tuning, local LLM, multilingual, support chat |

Scoring rationale: P0 = needed for coherence, safety and presentability; P1 = AI-engineering depth and portfolio credibility; P2 = optional.

## 5. Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Scope creep (frontend polish eats eval time) | High | High | Phase gates; Phase 3 can run in parallel with Phase 4; timebox UI to 3 weeks |
| Synthetic eval set is unrealistic or easy | Medium | High | Human review, red-team set, a style mix; report the limitations |
| LLM judge unreliable | Medium | Medium | Calibrate; publish agreement; keep rule-based checks primary |
| Instrument licensing (WEMWBS) | Medium | Low | Drop the route (O1) |
| Provider model deprecations or price changes (Gemini pricing change 2027-01-01) | High | Low | `LLMClient` abstraction; pricing table with dates; eval replay |
| Crisis false negatives | Low–Medium | Very high | Two layers, fail-safe, recall gate, always-visible help |
| Burnout / timeline | Medium | High | Each phase is shippable; v3.0 is usable after Phase 5 even without Phase 6 polish |

## 6. Milestones

| Milestone | Definition | Cumulative effort |
|---|---|---|
| M0 Baseline | Phase 0 exit | ~1 wk |
| M1 Correct & secure core | Phase 1 exit | ~3.5 wk |
| M2 AI pipeline | Phase 2 exit (`api-v1`) | ~6 wk |
| M3 Evaluated | Phase 3 exit (report published) | ~8 wk (parallel overlap) |
| M4 Product UI | Phase 4 exit | ~9.5 wk |
| M5 Live | Phase 5 exit | ~10.5–11 wk |
| M6 Portfolio-ready | Phase 6 exit | ~11.5–12 wk |

**Total:** ~12–15 weeks at ~20 h/week (≈ 240–300 h), or ~6–7 weeks full-time. Add a 20% buffer for unknowns found in Phase 0.

## 7. Definition of done (v3.0)

- [ ] Live public URL; mobile-usable; demo mode on.
- [ ] Every instrument passes golden tests; sources cited in the registry.
- [ ] Safety gate on every turn and on questionnaire items; crisis recall 100% on the frozen test set; fail-safe tested.
- [ ] No client-controlled state; authz matrix green; no raw text in logs; retention job running.
- [ ] Every LLM call: schema, prompt version, timeout, fallback, trace, cost.
- [ ] Eval report committed with baseline vs. v3 and limitations; CI eval gate active.
- [ ] Lighthouse/axe thresholds met; E2E suite green.
- [ ] README and resume contain only measured claims; ADRs up to date.
