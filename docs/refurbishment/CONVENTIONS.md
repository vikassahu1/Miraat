# Conventions (single source of truth)

Every other document and every step file uses the names and values here. If a document disagrees with this file, this file wins. Change a value here only together with a new entry in `DECISIONS.md`.

## 1. Session states

Exactly these eight, spelled exactly like this:

| State | Meaning | Allowed next states |
|---|---|---|
| `consent` | Session created, consent not yet recorded | `intake`, `abandoned` |
| `intake` | Waiting for the first free-text description | `refine`, `crisis`, `out_of_scope`, `abandoned` |
| `refine` | Clarifying questions to separate the top categories | `refine`, `instrument`, `crisis`, `out_of_scope`, `abandoned` |
| `instrument` | Questionnaire in progress | `report`, `crisis`, `abandoned` |
| `report` | Questionnaire scored, report shown | none (final) |
| `crisis` | Risk detected; fixed crisis response; questionnaire routing locked | none (final) |
| `out_of_scope` | Not a covered category; signpost to a professional | none (final) |
| `abandoned` | Session expired (TTL) | none (final) |

There is no separate "triage" or "scoring" state. Triage happens on the `intake → refine` transition; scoring happens on the `instrument → report` transition.

## 2. Category ids

| Group | Ids | Route |
|---|---|---|
| Covered | `depression`, `anxiety`, `trauma`, `alcohol`, `drug_use` | Questionnaire |
| Crisis | `suicidality` | Always `crisis`; never a questionnaire |
| Not covered | `bipolar`, `social_anxiety`, `ocd`, `eating`, `psychosis`, `personality`, `neurodevelopmental`, `impulse_control` | `out_of_scope` |

`wellbeing` is **not part of v3.0**. It is added only if the WEMWBS/SWEMWBS licence registration (DECISIONS O1) is completed before step 1.5 starts.

The evidence extractor scores all covered and not-covered ids (13 total). `suicidality` is handled only by the safety gate, not by the extractor.

## 3. Instruments

| Instrument id | Name | Category | Items | Score range | Bands (published) |
|---|---|---|---|---|---|
| `phq9` | Patient Health Questionnaire-9 | `depression` | 9 | 0–27 | 0–4 minimal, 5–9 mild, 10–14 moderate, 15–19 moderately severe, 20–27 severe |
| `gad7` | Generalized Anxiety Disorder-7 | `anxiety` | 7 | 0–21 | 0–4 minimal, 5–9 mild, 10–14 moderate, 15–21 severe |
| `pcl5` | PTSD Checklist for DSM-5 | `trauma` | 20 | 0–80 | ≥ 33 "may warrant further assessment"; below 33 "below the commonly used cut-off" |
| `audit` | Alcohol Use Disorders Identification Test | `alcohol` | 10 | 0–40 | 0–7 low risk, 8–15 increasing risk, 16–19 higher risk, 20–40 possible dependence |
| `dast10` | Drug Abuse Screening Test-10 | `drug_use` | 10 | 0–10 | 0 none, 1–2 low, 3–5 moderate, 6–8 substantial, 9–10 severe |

Scoring special cases:
- `audit` items 1–8 score 0–4; items 9–10 score 0, 2 or 4.
- `dast10` item 3 is reverse-scored (Yes = 0, No = 1); all other items Yes = 1, No = 0.
- `phq9` item 9 > 0 always raises the safety panel, whatever the total.

Step 1.5 must re-verify every row against the published source and record the URL and access date in the instrument YAML. If a source disagrees with this table, the source wins and this table is corrected.

## 4. Belief and policy constants (starting values)

| Name | Value | Meaning |
|---|---|---|
| `TAU` | 0.80 | Minimum probability of the top category to stop refining |
| `DELTA` | 0.30 | Minimum gap between top and second category to stop |
| `MAX_TURNS` | 6 | Maximum clarifying turns in `refine` |
| `EVIDENCE_WEIGHT` | 1.2 | Log-odds added per unit of `support` |
| `LOGODDS_CLIP` | 6.0 | Log-odds clipped to [−6, 6] |
| `AMBIGUOUS_FACTOR` | 0.5 | Weight multiplier when the turn is ambiguous |
| `OFF_TOPIC_LIMIT` | 2 | Off-topic turns before `out_of_scope` |
| `MAX_INPUT_CHARS` | 2000 | Max characters per user turn |

These live in one module, `backend/app/domain/constants.py`. Change them only by tuning on the eval **dev** split, and record each change in `DECISIONS.md`.

## 5. Timeouts and budgets

| Call | Timeout | Retries |
|---|---|---|
| Safety LLM check | 4 s | 1 on 429/5xx |
| Evidence extraction | 6 s | 1 on 429/5xx; 1 corrective re-prompt on invalid output |
| Question writer | 6 s | 1 on 429/5xx |
| Whole turn | 12 s | — |

- Rate limit: 20 turns per minute per IP.
- Global daily spend cap: `DAILY_SPEND_CAP_USD`. When it is reached, the app switches to template-only questions.

## 6. Retention

| Data | Anonymous | Account |
|---|---|---|
| In-progress session | 24 h | 7 days |
| Completed result and transcript | 24 h | Until deleted by the user, max 180 days |
| Decision logs (no raw text) | 30 days | 30 days |

## 7. Tooling and versions

- Python 3.12, managed with `uv` (lockfile committed).
- Lint and format with `ruff`. Type-check with `mypy` (strict on `domain/`, `instruments/`, `llm/`, `safety/`).
- Tests use `pytest` and `hypothesis`; HTTP mocking uses `respx`.
- Migrations use `alembic`.
- Frontend: Node LTS, `pnpm`, Next.js App Router (latest stable at step 4.1, pinned by the lockfile), TypeScript strict, Tailwind, shadcn/ui, Radix, TanStack Query, `openapi-typescript`, Playwright, Vitest.
- LLM SDK: `google-genai`. LangChain is removed in step 2.1.
- Observability: Langfuse (current Python SDK major at step 2.7), Sentry, `structlog`.

### Approved dependencies

These may be added in the step that names them without asking again: `pydantic-settings`, `structlog`, `alembic`, `argon2-cffi`, `slowapi`, `google-genai`, `tenacity`, `reportlab`, `jinja2`, `pyyaml`, `langfuse`, `sentry-sdk`, `respx`, `hypothesis`, `pip-audit`; frontend: `next`, `react`, `tailwindcss`, shadcn/ui + Radix packages, `@tanstack/react-query`, `openapi-typescript`, `lucide-react`, `@playwright/test`, `@axe-core/playwright`, `@lhci/cli`, `vitest`. Anything else needs the owner's approval.

## 8. Folder layout (target)

```
backend/
  app/
    api/            routers only
    domain/         state_machine.py, belief.py, policy.py, constants.py, models.py (pure, no I/O)
    safety/         rules.yaml, rules.py, gate.py, helplines.yaml
    llm/            client.py, gemini.py, fake.py, replay.py, prompts/, schemas.py, router.py, pricing.py
    instruments/    registry.py, scoring.py, data/*.yaml
    reports/        templates/, render.py, pdf.py
    persistence/    db.py, models.py, repositories.py, crypto.py
    privacy/        redaction.py
    observability/  logging.py, tracing.py
    jobs/           purge.py
    settings.py
    main.py         app factory only
  alembic/
  tests/
    unit/  api/  characterisation/
evals/
frontend/           Next.js app (replaces the current Tailwind stub in step 4.1)
docs/refurbishment/
```

## 9. API paths (v1)

```
POST   /api/sessions
GET    /api/sessions/current
POST   /api/sessions/{id}/consent
POST   /api/sessions/{id}/turns                       (header: Idempotency-Key)
GET    /api/sessions/{id}/events                      (SSE)
GET    /api/sessions/{id}/questionnaire
PUT    /api/sessions/{id}/questionnaire/items/{item_id}
POST   /api/sessions/{id}/questionnaire/submit
GET    /api/results/{id}
GET    /api/results/{id}/pdf
POST   /api/auth/signup | /api/auth/login | /api/auth/logout
GET    /api/me/results
DELETE /api/me/results/{id}
DELETE /api/me
GET    /api/me/export
GET    /api/helplines
GET    /healthz
GET    /readyz
```

## 10. Environment variables (v3)

`DATABASE_URL`, `GEMINI_API_KEY`, `ENCRYPTION_KEYS` (comma-separated, newest first), `SESSION_SECRET`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`, `SENTRY_DSN`, `DEMO_MODE`, `DAILY_SPEND_CAP_USD`, `ALLOWED_HOSTS`, `APP_ENV`, `LOG_LEVEL`.

Until step 1.3 replaces config loading, v2 still uses `GOOGLE_API_KEY`, `SECRET_KEY`, `ENCRYPTION_KEY`, `DATABASE_URL`, `BASE_URL`.

## 11. Git workflow

- One step = one branch = one pull request.
- Branch name: `v3/p<phase>-<step>-<slug>`, for example `v3/p1-5-instrument-registry`.
- Branch from an up-to-date `main` after every step listed in "Depends on" is merged.
- Commit, push and open a PR only when the owner asks at that moment.
- After merge, update `docs/refurbishment/STATUS.md`.

## 12. Hosting

- Backend: Fly.io (default). Use Railway only if Fly.io blocks deployment, and record that in DECISIONS.
- Database: Neon. Frontend: Vercel.
