# Repository Audit

> Commit audited: `main`@`60f77e4` (64 commits, 2024-11-29 → 2025-10-28). Paths are relative to `backend/` unless stated otherwise.
> Branch check (2026-12-05): the v2 refurbishment branch `Refurbishing_project`@`77a7bf8` is fully contained in `main`. `main` is 5 commits ahead, and those commits change only `README.md`. So this audit covers all v2 work.
> Method: every Python module, template, JS file, config and JSON data file was read. Data-file shapes were checked with a read-only Python script.
> **Not done:** the app was not run during the audit. That needs a Gemini key, Postgres and a ~1.6 GB BART download. Runtime behaviour below comes from reading code, and Phase 0 (`PLAN.md`) reproduces each critical finding as a failing test before it is fixed.

---

## 1. Repository structure

```
Miraat/
├── ARCHITECTURE.md, README.md, LICENSE      # README contains unverified metrics (§9)
├── docker-compose.yml                       # backend + postgres:15 + node:18 tailwind watcher
├── env.example, setup_backend.bat
├── frontend/                                # only tailwind config + package.json (watch script)
└── backend/
    ├── main.py                  (638 lines)  # app factory, auth, legacy v1 API, chatbot, DI wiring
    ├── app/
    │   ├── api/v1/ui.py         (217)        # HTMX endpoints: conversation_turn, submit_assessment
    │   ├── api/v1/history.py    (138)        # history list / PDF / delete
    │   ├── logic/conversation.py(185)        # funnel state transitions
    │   ├── logic/assessment.py  (42)
    │   ├── services/            # conversation, triage (BART), assessment, report, pdf, security, schemas, config
    │   ├── privacy/redaction.py (189)        # spaCy + regex PII redaction
    │   └── safety/checker.py    (27)         # keyword crisis check
    ├── core_logic/
    │   ├── Assessment/          # mapping.json, test_data.json, abbreviation_map.json, test_inference.py (874), main.py (legacy BART)
    │   ├── LLM/                 # llm_endpoint.py (LangChain Gemini clients), main.py (legacy google.generativeai)
    │   ├── ChatBot/main.py      # legacy LangChain chatbot
    │   ├── Data/                # SQLAlchemy models + legacy Pydantic schemas
    │   └── Accessories/         # logger, CustomException, utils, helplines.json
    ├── templates/ (+ partials/) # 8 pages + 4 HTMX partials
    ├── static/                  # css (output.css compiled + 1,241-line custom-styles.css), js (5 files), 22 stock images
    ├── tests/                   # 11 files, script-style (§8)
    ├── build/, miraat_backend.egg-info/   # committed build artefacts
    └── Dockerfile, pyproject.toml, generate.py, start_server.bat
```

## 2. Architecture as built

```mermaid
flowchart LR
  B[Browser: Jinja + HTMX + localStorage JWT] -->|POST form incl. session_data_json| UI[app/api/v1/ui.py]
  UI --> L[app/logic/conversation.py]
  L --> R[redact_pii spaCy]
  L --> C[check_for_crisis — first turn only]
  L --> T[TriageService BART-large-mnli]
  L --> CS[ConversationService Gemini 2.5 Flash T=1.0]
  UI --> AS[AssessmentService]
  AS --> TI[test_inference.py scoring]
  AS --> RS[FinalReportService 3 LLM calls]
  AS --> DB[(Postgres test_history, Fernet text)]
  B -->|?user_name=| H[app/api/v1/history.py — no auth]
  H --> DB
  B --> M[main.py legacy endpoints + global Chatbot]
```

**Layering.** There is a sensible intent (api → logic → services), but it is undermined in several ways:

- Dependency-injection placeholders (`ui.py:23-37`, `history.py:18-22`) are overridden in `main.py:474-494`.
- `history.py:12` does `from main import get_db`, a **circular import** between a router and the app module.
- `main.py` holds four unrelated concerns: auth, legacy "Phase 1" endpoints, a legacy chatbot, and wiring.
- Two parallel LLM stacks exist:
  - `core_logic/LLM/main.py`: `google.generativeai`, `gemini-2.0-flash`.
  - `core_logic/LLM/llm_endpoint.py`: `langchain_google_genai`, `gemini-2.5-flash`.
- Three Gemini clients are created, all with the same model and different temperatures; `llm_creative` and `llm_fast` are unused.
- The knowledge base is loaded in `main.py:437-461`. On a missing file it silently degrades to `{}` (prints "FATAL" and keeps running).

**Configuration.** Spread across `load_dotenv()` calls in five modules:

- `main.py:62-63` does `os.environ["SECRET_KEY"] = SECRET_KEY`, which raises `TypeError` if the env var is unset. `core_logic/LLM/main.py:12` and `ChatBot/main.py:22-26` do the same.
- No settings object and no validation at startup, except Fernet key validation in `security_service.py`.

**Logging.**
- `core_logic/Accessories/logger.py` does `os.makedirs(logs_path)` where `logs_path` already ends in the log *file name*, so it creates a directory per process start.
- Logs go to a local file only. Most diagnostics use `print`.
- **Full user text is logged** at INFO (`conversation.py:39,79`, `main.py:162`).

**Error handling.**
- Broad `except Exception` everywhere.
- Raw exception strings are rendered to users (`ui.py:115,131,206`; `main.py:186`).
- `CustomException` wraps errors with file and line info that never reaches structured logs.

## 3. Endpoint inventory

| Method + path | File | Auth | Status |
|---|---|---|---|
| GET `/`, `/about`, `/helplines`, `/login`, `/history`, `/chatbot` | `main.py:112-355` | none (client-side `alert()` gate on some) | pages |
| POST `/register`, `/token` | `main.py:308,334` | — | JWT issued; **never verified by any data endpoint** |
| GET `/test-history?user_name=` | `main.py:359` | **none** | legacy; reads a column (`userinput`) the model no longer has |
| POST `/get_solution_text/` | `main.py:152` | none | legacy; calls `store()` with removed columns |
| POST `/start_chatbot_session`, `/chatbot_response` | `main.py:398,407` | none | **global singleton chatbot shared by all users** (`main.py:373-381`) |
| GET `/assessment` | `main.py:518` | none | renders `assessment.html`, **which does not exist** |
| POST `/assess_text/`, `/get_test_questions/`, `/get_inference_from_test/` | `main.py:524-638` | none | legacy; `main.py:579` path bug `'core_logic' 'Assessment'` (implicit string concat) |
| GET `/ui/`, `/ui/initial_chat_view` | `ui.py:211,43` | none | current flow |
| POST `/ui/conversation_turn` | `ui.py:53` | none | current flow; trusts client `session_data_json` |
| POST `/ui/submit_assessment` | `ui.py:140` | none | trusts client state + client-supplied `username` |
| GET `/api/v1/history/user-history?user_name=` | `history.py:26` | **none** | IDOR: lists anyone's records |
| GET `/api/v1/history/{id}/report?user_name=` | `history.py:43` | **none** | IDOR: decrypts + downloads anyone's report; regenerates the report with 3 fresh LLM calls on every download |
| DELETE `/api/v1/history/{id}?user_name=` | `history.py:125` | **none** | IDOR: deletes anyone's record |

There is no `/health` endpoint, no versioned JSON API for the conversation, and no OpenAPI contract that the UI uses.

## 4. Database design

`core_logic/Data/database.py`:

| Table | Columns | Problems |
|---|---|---|
| `user_info` | `name` (**PK**), age, gender, email (unique), hashed_password | Username as primary key; no `id`, no `created_at`; age/gender collected and then sent to the LLM (legacy) |
| `test_history` | test_id serial, date (naive `datetime.now`), user_name (no FK), encrypted_session_data (Text), encrypted_final_report (Text) | No FK to user; naive timestamps; the session blob is double-encrypted (inner fields + whole blob) and the report is stored twice; no key version; no retention field; nothing is queryable for analytics or evals |

No migrations: `Base.metadata.create_all` at import (`main.py:53`). The README and ARCHITECTURE.md describe a JSONB column that doesn't exist.

## 5. AI pipeline — complete execution trace

**Turn 1** (`POST /ui/conversation_turn`, no `session_data_json`):

1. `ui.py:69` `redact_pii(user_input)`.
2. `ui.py:78` builds `StartRequest(consent_given=True)`. **Consent is asserted by the server, not recorded.**
3. `conversation.py:31` runs `redact_pii` **again**.
4. `conversation.py:32` `check_for_crisis` is a 12-substring match. On a hit it raises `HTTPException(422)`. `ui.py:128` catches it and renders `"Error: 422: High-risk content detected…"` in the chat partial. **No helpline is shown and the input is lost.**
5. `generate_probing_question`: a free-text Gemini call (temperature 1.0) with a fixed fallback string.
6. A `SessionData` with `status="priming"` is serialised **into the HTML** as a hidden field (`assessment_workspace.html:21`, chat partial likewise).

**Turn 2** (`priming`, `conversation.py:87-118`):

7. All user turns are concatenated and sent to `TriageService.get_initial_hypotheses`: `pipeline("zero-shot-classification", "facebook/bart-large-mnli")` with `multi_label=True` over the **12** broad labels. It keeps the top 3.
   - `multi_label=True` scores are independent sigmoids. Renormalising them to sum to 1 (`conversation.py:103-112`) discards absolute evidence: three weak 0.05s become 0.33 each.
   - BART runs synchronously inside an `async def` handler, blocking the event loop (≈0.3–1 s CPU per call; to be measured in Phase 0).
8. Status becomes `refining_broad`, then a differentiating question is generated (step 11).

**Turns 3+** (`refining_broad` / `refining_sub`):

9. `evaluate_user_answer` (`conversation_service.py:103`): LangChain `PydanticOutputParser` + prompt → `Verdict{supported_category, reasoning, confidence_score}`.
   - Uses **prompt-based** JSON instructions rather than the provider's native schema mode, although `with_structured_output` is set up in `__init__` and is used for question generation.
   - On any failure it returns `{}`, and the belief stays unchanged **silently**.
   - The schema forces one winner. There is no "neither", "unclear" or "off-topic" outcome.
10. `update_belief_state` (`:174-209`): winner × (1+c), others × (1−c/2), renormalise.
    - Not a likelihood model.
    - Two "confident" answers push any candidate past 0.90, so the system tends to converge fast regardless of evidence. This is a plausible reason for "5–7 turns", but nothing measures it.
    - An answer supporting a category **outside** the top 3 is discarded, so a wrong BART top-3 can never be recovered.
11. `check_funnel_completion` (`:211`): top ≥ 0.90.
    - **No max-turns limit, no margin test, no out-of-scope exit.** If the judge keeps failing, the loop never ends.
12. `generate_differentiating_question` (`:230`): LangChain `with_structured_output(QuestionGenerationPlan)`, top-2 candidates, last 6 turns. "Reasoning" is printed to stdout only.
13. On subcategory completion, status becomes `assessing` and `get_assessment_for_category` looks up the first test name, then the abbreviation, then the question bank (`assessment_service.py:22-63`).
    - **For `Suicidal_Tendencies` (C-SSRS), `Attention_Deficit_Hyperactivity_Disorder` (VADRS) and `Intermittent_Explosive_Disorder` (IEDS) there is no question bank, so the user gets an empty form.**
    - Routing someone with suicidal ideation to a self-administered C-SSRS form would itself be inappropriate.

**Submit** (`POST /ui/submit_assessment`):

14. Answers are collected as `answer_<id>` → `{str_id: int}`, scored by `get_inference` (§6), then `FinalReportService` makes **three more LLM calls** (opening, findings, steps).
    - The persona is "empathetic AI psychologist" / "clinical assistant".
    - The output is free prose with no grounding check. Section failures render `"Error generating content for this section."` into the report.
15. `save_assessment_history` encrypts and stores. The username comes **from a hidden form field filled from localStorage**.

**Determinism and auditability:**
- Every LLM runs at temperature 1.0.
- No prompt versions, no model/version recorded, no per-decision persistence. "Reasoning" goes to `print`.
- Belief trajectories are lost after the response.
- **Nothing is measured**: no latency, token, cost or accuracy data exists.

## 6. Questionnaire data and scoring (critical correctness)

`core_logic/Assessment/test_data.json` holds 13 banks. The form posts `option_id` as the value (`templates/partials/assessment_workspace.html:43-44`).

| Instrument | Stored option_ids | Scoring code (`test_inference.py`) | Result |
|---|---|---|---|
| PHQ-9 (9 q) | 0–3 | `answer-1` (`:20`); bands start at `score>=1` (`:23`) | **Off by −9.** All "Not at all" → −9 → "Score outside expected range". Max is 18, not 27. |
| GAD-7 (7 q) | 0–3 | `answer-1` (`:87`) | **Off by −7.** Severe anxiety is unreachable. |
| PCL-5 (20 q) | 0–4 | `answer-1` | **Off by −20.** The 33 cut-off is effectively 53. |
| Y-BOCS, LSAS, EAT-26 | 0-based | `answer-1` | Off by −n. EAT-26 also ignores its 3-2-1-0-0-0 and reverse-scored-item rules. |
| AUDIT (10 q) | 0–4 | `if question_id in ans` with **int** keys (`:339,348`); form keys are **str** | **Every answer is skipped → score 0** → "Low Risk". Q9/10 scoring (0/2/4) is also wrong. |
| ASRS (9 q) | 0–3 | sums raw values; ids are strings, so it works | Invented thresholds; not the published ASRS scoring. |
| MSI-BPD (10 q) | 0–1 | counts `answer == 2` (`:256`) | **Always 0.** |
| DAST-10 (10 q) | 0–1 | sums raw; bands 10–40 (`:402-413`) | Max possible is 10, so it is **always "No Risk" or "Low Risk"**. Published bands are 0 / 1–2 / 3–5 / 6–8 / 9–10. |
| MDQ (17 q) | 0–3 | positional counter, `answer == 1` | Ordering-dependent; MDQ criteria are only partially implemented. |
| PANSS (10 q) | 1–7 | sums raw | **Clinician-rated instrument presented as self-report.** |
| WEMWBS (14 q) | 1–5 | `answer-1` | Off by −14. Bands invented. Licence requires registration. |
| C-SSRS, VADRS, IEDS | — | missing | Empty form; `get_inference` falls through to "Evaluation not available". |

**Conclusion: in the current build, no routed questionnaire produces a correct published score**, with the possible exception of the ASRS sum, whose bands are invented. There are no unit tests for any of these functions.

## 7. Privacy and safety implementation

Detail and remediation are in `SECURITY_AND_SAFETY.md`.

- `app/privacy/redaction.py`:
  - Regex for email, phone and card (with a Luhn check) plus spaCy `en_core_web_sm` for PERSON/ORG/GPE/LOC. That is reasonable for a v1.
  - However: the phone regex matches any 10-digit run; GPE/LOC redaction removes clinically neutral context ("I moved to Mumbai"); preprocessing that capitalises words after "i am" can turn symptoms into names ("I am Anxious" → `[PERSON]`?). This must be checked in the Phase 3 red-team set.
  - When spaCy is missing, redaction **silently returns the raw text** (`redaction.py:60-61`).
- `app/safety/checker.py`:
  - 12 substrings.
  - Misses "don't want to wake up", "better off without me", "hurt myself", "overdose" and typos.
  - Fires on negations ("I'm not suicidal").
  - Only checked at `start_conversation`; **never on later turns or on questionnaire answers** (PHQ-9 item 9 is the self-harm item).
- `security_service.py`:
  - Fernet (AES-128-CBC + HMAC-SHA256), output base64-encoded **twice** (Fernet tokens are already urlsafe-base64).
  - No key versioning or rotation (MultiFernet).
- Auth:
  - JWT (HS256, 30 min) stored in localStorage.
  - `passlib[bcrypt]==1.7.4` is incompatible with bcrypt ≥ 4.1 (known warning or crash at runtime).
  - `datetime.now()` (naive local time) is used for `exp`.

## 8. Tests

| File | Nature |
|---|---|
| `test_complete_flow.py`, `test_endpoints*.py`, `test_assessment_direct.py` | Import `main.app`, which needs a live DB, `ENCRYPTION_KEY`, a Gemini key and the BART download. Mostly `print`-driven with few assertions. |
| `test_ui_flow.py`, `test_subcategory_flow.py` | Call real services (LLM network calls). |
| `test_abbreviation_fix.py` | Checks the JSON mapping; the only hermetic test. |
| `test_clean_ui.py`, `test_conversation_service.py` | **No test functions.** |
| `test_endpoints_to_add.py` | Async functions with no test runner configuration. |

Missing:
- Scoring unit tests (which would have caught §6).
- Belief-update tests.
- Auth/authorization tests.
- Crisis tests.
- Redaction tests.
- Contract tests, E2E, any CI.

## 9. Documentation accuracy

`README.md` claims items that the code doesn't support. These must be removed before the repo is shown to anyone:

| Claim | Reality |
|---|---|
| "13 potential diagnostic paths" | 12 broad categories, 16 subcategories, 13 question banks |
| "95% confidence threshold" (`README.md:545`) | `config.py` = 0.90 |
| "75% reduction in questions asked" | Not measured |
| ">95% PII detection rate", "0 false negatives on test corpus" | No corpus or measurement exists |
| "AES-256 encryption" | Fernet = AES-128-CBC + HMAC |
| "LLM caching via LangChain" | Not configured |
| "PostgreSQL JSONB" | `Text` column |
| "Deployment Ready: Cloud Run…" | No deployment config |
| "diagnostic" language throughout | The product must be framed as screening |

## 10. Deployment readiness

- `Dockerfile`:
  - Single stage, `python:3.12-slim`, `pip install .` pulls **torch 2.5.1 + transformers** (multi-GB image).
  - The BART model is downloaded at first request (cold start of minutes).
  - spaCy model download not included.
  - Runs as root, no healthcheck, no `--proxy-headers`, single uvicorn worker.
- `pyproject.toml`:
  - Mixes pinned and unpinned dependencies; `pytest` is in runtime deps.
  - `sentence-transformers` and `scikit-learn` are unused; `fpdf` and `reportlab` are both listed.
  - `packages=["core_logic"]` omits `app`.
- `docker-compose.yml`: dev-only (bind mount, Postgres port exposed, a Node watcher). `env.example` has `DATABASE_URL` interpolation that `.env` loaders do not expand.
- No CI/CD, migrations, health checks, backups, error monitoring, domain or TLS.
- Local Python is 3.9.6; the project needs ≥ 3.10 (uses `str | None`).

## 11. Technical debt inventory

| # | Item | Location | Severity | Action |
|---|---|---|---|---|
| TD1 | Wrong scoring for all instruments | `test_inference.py` | **Critical** | Replace with an instrument registry + golden tests |
| TD2 | Unauthenticated history (list, download, delete) | `history.py` | **Critical** | Server sessions + user_id scoping |
| TD3 | Client-held, trusted session state | `ui.py:57,85,143` | **Critical** | Server-side session store |
| TD4 | Crisis check first-turn only; renders as an error | `conversation.py:32`, `ui.py:128` | **Critical** | Safety gate every turn + crisis UI |
| TD5 | Shared global chatbot | `main.py:373-410` | High | Delete |
| TD6 | Routes to missing/clinician instruments | `mapping.json`, `test_data.json` | High | Narrow catalogue (D1) |
| TD7 | Unbounded funnel, no out-of-scope, T=1.0 | `conversation_service.py`, `llm_endpoint.py` | High | State machine + max turns |
| TD8 | No eval/trace/metrics | — | High | Phase 3 |
| TD9 | Legacy v1 endpoints + dead templates | `main.py:513-638`, `static/js/script.js` | Medium | Delete |
| TD10 | Circular import, scattered config, `print` logging | multiple | Medium | Restructure + settings + structlog |
| TD11 | No migrations; username PK | `database.py` | Medium | Alembic + new schema |
| TD12 | Three CSS systems, stock imagery | `static/` | Medium | Design system (Phase 4) |
| TD13 | Committed build artefacts | `build/`, `egg-info`, `output.css` | Low | Remove + gitignore |
| TD14 | Inaccurate README | `README.md` | High (reputational) | Rewrite in Phase 6; strip false claims in Phase 0 |
| TD15 | Report regenerated by 3 LLM calls on each PDF download | `history.py:101` | Medium | Render stored report |

## 12. Bugs and risks — ranked

1. Questionnaire scores are incorrect (TD1). Users would get wrong severity bands.
2. Anyone can read or delete anyone's encrypted history by guessing a username (TD2).
3. Crisis disclosures after turn 1 get no response; on turn 1 the user sees an error (TD4).
4. Suicidality category routes to an empty questionnaire (TD6).
5. Client can forge `status=assessing` with an arbitrary `final_category` and skip the funnel (TD3).
6. Legacy chatbot leaks one user's conversation to the next (TD5).
7. Raw user text is written to log files (§2).
8. Infinite refinement loop when the judge keeps failing or stays below threshold (TD7).
9. PDF download triggers new LLM calls, so the downloaded report can differ from the one shown (TD15).
10. Startup crashes on a missing `SECRET_KEY` with a non-obvious `TypeError` (§2).
