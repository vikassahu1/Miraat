# Security, Privacy & Safety

> Scope: technical controls. **Clinical validation is out of scope and must not be claimed.**

## 1. Current posture (summary of verified findings)

| # | Finding | Location | Severity |
|---|---|---|---|
| S1 | History list, download and delete need only `?user_name=` (IDOR) | `app/api/v1/history.py:26,43,125`; `main.py:359` | Critical |
| S2 | Session state round-trips through the browser and is trusted | `app/api/v1/ui.py:57,85,143,156` | Critical |
| S3 | Crisis check only on turn 1; shown as an error; never on questionnaire items | `app/logic/conversation.py:32`; `ui.py:128` | Critical |
| S4 | Suicidality routes to a missing C-SSRS questionnaire (empty form) | `mapping.json`, `test_data.json` | Critical |
| S5 | Shared global chatbot instance across users | `main.py:373-410` | High |
| S6 | Raw user text logged to files | `conversation.py:39,79`; `main.py:162` | High |
| S7 | JWT in localStorage, verified only client-side; username taken from a hidden form field | `templates/assess.html:91-95`; `assessment_workspace.html:110-130` | High |
| S8 | CORS `*` with credentials | `main.py:99-105` | Medium |
| S9 | Exception text rendered to users | `ui.py:115,131,206`; `main.py:186` | Medium |
| S10 | Consent asserted server-side as `True`; not recorded | `ui.py:78` | Medium |
| S11 | Redaction silently disabled if the spaCy model is missing | `app/privacy/redaction.py:60` | Medium |
| S12 | No key rotation; no retention or deletion policy; no rate limiting | — | Medium |
| S13 | Age/gender/name sent to the LLM in legacy paths | `core_logic/LLM/main.py`, `ChatBot/main.py` | Medium |
| S14 | No CSRF protection (once cookies are used it will be required) | — | Medium (future) |

## 2. Threat model (STRIDE-lite)

| Asset | Threats | Controls (target) |
|---|---|---|
| Conversation text, scores | Disclosure (IDOR, logs, third-party LLM, traces), tampering | AuthZ by `user_id`/`session_id` cookie; encryption at rest; redaction before egress; no raw text in logs; demo-only trace payloads |
| Session state | Tampering (skip funnel, force category) | Server-side state; versioned updates; allowed-transition table |
| Accounts | Credential stuffing, session theft | argon2id; rate-limit login; HttpOnly+Secure+SameSite=Lax cookies; CSRF token for unsafe methods; session rotation on login |
| LLM layer | Prompt injection, unsafe output, cost abuse | User text in delimited data fields only; schema-constrained outputs; enum validation; output post-checks; per-IP/session rate + token budgets |
| Availability | Provider outage, spikes | Timeouts, fallbacks, crisis path independent of LLM; global daily spend cap |
| Users in distress | Missed risk; harmful generated text | Safety gate every turn + item rules; fixed crisis copy; no free-form clinical advice |

## 3. Recommended controls

### 3.1 Identity, sessions, authorisation
- **Anonymous session:** a server-generated UUID in an `HttpOnly; Secure; SameSite=Lax` cookie. Row in `sessions` with `expires_at`.
- **Optional account:** email + password (argon2id via `argon2-cffi`). Login rotates the session id. Logged-in sessions get `user_id`. An anonymous session can be **claimed** on sign-up.
- **Every history query is `WHERE user_id = :current_user`.** Tests assert 404 (not 403) for other users' ids.
- Drop JWT-in-localStorage. With Next.js rewrites the API is same-origin, so cookies work without CORS.
- CSRF: double-submit token header (`X-CSRF-Token`) on POST/DELETE.

### 3.2 Data protection
- **Redact once at ingress.** Store the redacted text; never store raw text. (Trade-off: the original wording is lost. That's acceptable for a screening demo.)
- Encrypt `turns.content` and report fields with **MultiFernet** (key id prefix, rotation supported). Single base64 only. Keys come from the host's secret store.
- Make the encryption claim accurate in docs: "Fernet (AES-128-CBC + HMAC-SHA256)".
- Logs: structured JSON, **no user text**, only ids, states and metrics. A log filter test asserts that no `content` field reaches the logger.
- Fail closed: if the redaction model fails to load, the app refuses to start (readiness check fails).

### 3.3 Retention and user rights
| Data | Anonymous | Account |
|---|---|---|
| In-progress session | 24 h TTL then purge | 7 days |
| Completed result + transcript | 24 h (demo) | Until deleted by user; default 180 days, then purge |
| Decision logs (no raw text) | 30 days | 30 days |
| Traces (Langfuse) | demo only; Langfuse retention setting | metadata only |

- Endpoints: `DELETE /api/me/sessions/{id}`, `DELETE /api/me` (account + all data), `GET /api/me/export` (JSON).
- The purge job runs as a scheduled task (host cron, or a FastAPI startup-scheduled loop for the demo). Every run is logged with counts.

### 3.4 LLM-specific controls
- User text is passed only inside clearly delimited data blocks. System prompts state that the text is data, not instructions.
- Outputs are enum/schema-constrained. Categories outside the registry are rejected.
- **Question post-checks:**
  - ≤ 280 chars, one question mark;
  - blocklist of diagnostic phrasing ("you have", "diagnosed", "disorder");
  - no `[PERSON]`/`[EMAIL]` placeholders echoed;
  - no URLs.
- The report never contains generated advice about medication, diagnosis or treatment. Next steps are templated.
- **Budget guards:** max 2,000 input chars per turn, max 6 refine turns, per-session token cap, per-IP rate limit (`slowapi`, e.g. 20 turns/min), and a global daily $ cap that switches to template-only mode.

### 3.5 Web hardening
- Security headers (CSP default-src 'self'; frame-ancestors 'none'; HSTS) via middleware or Next config.
- Errors: a generic message + correlation id to the user; details in logs.
- Dependency scanning: `pip-audit` + `npm audit` in CI; Dependabot.

## 4. Crisis and safety design

**Principle: the crisis response must not depend on any model being available or correct.**

1. **Layer 1, rules (every turn, every free-text field):**
   - Curated phrase and regex list covering explicit, indirect and passive ideation, self-harm, method mentions and intent to harm others.
   - Normalisation: lowercase, de-leet, collapse repeats, common misspellings.
   - Negation handling flags *possible*, not *clear*.
   - Versioned file `safety/rules.yaml` with tests per rule.
2. **Layer 2, LLM `RiskAssessment`** (cheap model, parallel). `possible` or `imminent` → crisis. **On error or timeout: show the helpline banner, and continue only if Layer 1 was clear.**
3. **Instrument item rules:** PHQ-9 item 9 > 0 → crisis-resources panel shown with the results. This doesn't block results, but it can't be dismissed without acknowledgement.
4. **Crisis state UX:**
   - A fixed, reviewed message (not generated): acknowledges, encourages immediate contact, and shows region-appropriate helplines from `helplines.yaml` (India: Tele-MANAS 14416; KIRAN 1800-599-0019; plus 112 emergency; international: findahelpline.com). **Verify numbers at implementation; record source + date.**
   - Questionnaire routing is locked for the session. The user can still view resources and end the session.
5. **Always visible:** a "Get help now" control on every screen.
6. **Copy:** "screening", never "diagnosis". The non-diagnostic statement appears on landing, consent, results and PDF.

## 5. Testing strategy

| Layer | Tests |
|---|---|
| Unit | Scoring golden tests per instrument; belief properties (Hypothesis); state-transition table; redaction cases (names, phones, emails, Indian formats, false positives like "I am Anxious"); rule-based crisis detector per rule incl. negations |
| API | Authz matrix (anon vs. user A vs. user B on every endpoint); state tamper attempts rejected; CSRF; rate limit; idempotency |
| Failure injection | LLM timeout, 429, malformed JSON, provider down → expected fallback + crisis path still works (`respx`/fake client) |
| Eval | Crisis recall gate, red-team set (`EVALUATION_AND_OBSERVABILITY.md`) |
| E2E (Playwright) | Happy path; crisis path on turn 1 and turn 3; PHQ-9 item 9 path; delete-my-data |
| Security scan | `pip-audit`, `npm audit`, optional OWASP ZAP baseline against staging |

## 6. What is not claimed

- No clinical validation, no regulatory status (not a medical device), no suitability for people in crisis beyond signposting.
- Synthetic-data evaluation only.
- These statements go in the README, About page and eval report.
