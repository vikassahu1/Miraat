# Architecture & Product Decisions (ADR log)

Status values:
- **Decided:** agreed with the owner.
- **Proposed:** recommended, pending evidence or implementation.
- **Open:** not yet decided.

Change a decision by adding a new entry that supersedes it; don't edit history.

---

## D1 — Narrow, verified instrument catalogue · **Decided** (2026-12-04)
- **Context:**
  - 16 routed instruments, of which 3 have no question data.
  - PANSS is clinician-rated.
  - Scoring is wrong for most of them (`REPOSITORY_AUDIT.md` §6).
  - Licensing is unclear for several.
- **Alternatives:**
  - (a) keep all 12 categories and fix everything;
  - (b) narrow to verified self-report instruments;
  - (c) PHQ-9 + GAD-7 only.
- **Decision:** (b).
  - Routes: PHQ-9, GAD-7, PCL-5, AUDIT, DAST-10, plus WEMWBS/SWEMWBS only if licence registration is completed.
  - Suicidality → crisis path, never a questionnaire.
  - All other categories → `out_of_scope` with signposting.
- **Reasoning:** correctness and defensibility over breadth; a smaller test surface; avoids administering clinician tools.
- **Trade-offs:** less coverage; the "13 categories" headline is lost (it was inaccurate anyway).
- **Evidence:**
  - Audit §6.
  - C-SSRS free-use terms: https://cssrs.columbia.edu/the-columbia-scale-c-ssrs/cssrs-for-communities-and-healthcare/
  - PHQ/GAD free reproduction statement (secondary; verify at the primary source).

## D2 — Anonymous-first sessions, optional account · **Decided** (2026-12-04)
- **Context:**
  - Session state is held by the client (tamperable).
  - JWT is in localStorage.
  - The history API is unauthenticated.
  - A login wall adds friction for demo reviewers.
- **Alternatives:** accounts required; anonymous only; anonymous-first + optional account.
- **Decision:** anonymous-first.
  - Server-side sessions (HttpOnly cookie).
  - An optional email/password account (argon2id) to save history and PDFs; it claims the anonymous session.
- **Reasoning:** removes friction, fixes tampering and IDOR by design, keeps the feature.
- **Trade-offs:** session-claim logic; CSRF handling needed.
- **Evidence:** `SECURITY_AND_SAFETY.md` S1, S2, S7.

## D3 — Frontend: Next.js + typed JSON API · **Decided** (2026-12-05; owner delegated the choice)
- **Context:** the UI needs a full rebuild (three CSS systems). The owner wants app-like interactions. The backend must become a JSON API regardless (server state, eval harness).
- **Alternatives:** HTMX + Jinja rebuild; Next.js; SvelteKit/Remix (not considered further: less career signal, no benefit here).
- **Decision:**
  - Next.js App Router + TypeScript + Tailwind + shadcn/ui/Radix + TanStack Query.
  - OpenAPI-generated client.
  - Same-origin via Next rewrites. Vercel hosting.
- **Reasoning:** interaction needs (SSE stage status, one-question flows, resume, debug panel); accessible primitives; typed contract; career fit (AI Product Engineer, FDE).
- **Trade-offs:** about +1–1.5 weeks; two deployables; a second toolchain.
- **Exit ramp:** the JSON API can back an HTMX UI if time runs short.
- **Evidence:** `UI_UX_AUDIT.md` §2.

## D4 — Model architecture: bounded hybrid with routing (Approach C) · Structure **Decided** (2026-12-05); triage model **Open until step 3.3**
- **Context:** v2 lets an LLM verdict at T=1.0 drive the funnel; BART is a hard top-3 gate; nothing is measured.
- **Alternatives:**
  - A: keep the v2 hybrid.
  - B: LLM structured extraction + deterministic control.
  - C: B + per-task model routing + explicit fallbacks.
- **Decision:**
  - Adopt C's structure now.
  - Choose the triage model (BART vs. cheap LLM vs. strong LLM) from the Phase 3 benchmark on the frozen test split.
  - Drop BART from production if it doesn't win on accuracy per $ and latency.
- **Reasoning:** bounded, typed, persisted, measurable decisions; cheapest model that meets the gates.
- **Trade-offs:** two LLM calls per turn; more domain code.
- **Evidence:**
  - `AI_ARCHITECTURE_REVIEW.md` §4.
  - BART baseline literature: https://arxiv.org/pdf/2606.04274, https://arxiv.org/abs/2406.08660

## D5 — No vector RAG, no fine-tuning, no local LLM in v1 · **Decided** (2026-12-05)
- **Context:** the brief asks for these to be justified, not assumed.
- **Decision:**
  - A deterministic versioned registry (instruments, bands, next-step templates, helplines) instead of RAG.
  - Fine-tuning is postponed until the eval shows a specific failure and ≥ 300 reviewed examples exist; even then, a small encoder classifier comes first.
  - Ollama only as a P2 benchmark for PII/risk pre-processing.
- **Reasoning:** exact reproduction is required; no measured failure exists; the demo host has no GPU.
- **Trade-offs:** fewer buzzwords; must be explained in interviews (which is a strength).
- **Evidence:** `AI_ARCHITECTURE_REVIEW.md` §6.

## D6 — Observability: Langfuse Cloud + Sentry + structured logs · **Decided** (2026-12-05)
- **Alternatives:** LangSmith (tied to LangChain, which is being removed); self-hosted Langfuse (ClickHouse+Redis ops); Phoenix/Arize; OTel → Grafana only.
- **Decision:**
  - Langfuse Cloud Hobby with the OTel-based Python SDK (current major at implementation time).
  - Redacted payloads in demo mode only.
  - Prompts versioned in git.
- **Reasoning:** free tier; OTel-based; appears in the job postings examined (Reflow, Kobie); datasets/experiments support eval comparison.
- **Evidence:**
  - https://langfuse.com/pricing
  - https://langfuse.com/docs/observability/sdk/python/setup
  - `MARKET_RESEARCH.md`.

## D7 — Hosting: Fly.io + Neon + Vercel · **Decided** (2026-12-05)
- **Alternatives:** Render (free tier cold starts and 90-day DB expiry); Cloud Run + Cloud SQL (DB cost); a single VPS (more ops).
- **Decision:** one backend container on Fly.io, Neon free Postgres, Vercel Hobby. Switch to Railway only if Fly.io blocks deployment in step 5.1, and record the switch as a new entry.
- **Reasoning:** ≈ $7–11/month; simple; health checks and release commands; regions near India.
- **Evidence:** `DEPLOYMENT_PLAN.md` §2.

## D8 — Remove the legacy surface · **Decided** (2026-12-05)
- **Scope:**
  - Phase-1 endpoints (`/assess_text/`, `/get_test_questions/`, `/get_inference_from_test/`, `/get_solution_text/`, `/test-history`, `/assessment`).
  - The global Chatbot and `/chatbot`.
  - `core_logic/LLM/main.py`, `core_logic/Assessment/main.py`.
  - `static/js/script.js`, html2pdf, `build/`, `egg-info`, the committed `output.css`.
  - LangChain.
- **Reasoning:** dead or unsafe code, plus security exposure (S5).
- **Trade-offs:** "Help Chat" disappears. It may return as a scoped, safety-gated P2 feature.

## D9 — Python tooling: uv + ruff + mypy + pytest + Hypothesis · **Decided** (2026-12-05)
- **Reasoning:** fast, reproducible lockfile; type-checking where correctness matters most.

## D10 — Report generation: templates first, LLM reflection optional · **Decided** (2026-12-05)
- **Context:** v2 generates 3 free paragraphs with an "AI psychologist" persona and regenerates them on every PDF download.
- **Decision:**
  - Score, band meaning and next steps are templated per instrument and band.
  - An optional ≤ 80-word grounded reflection, with an unsupported-claim check.
  - The PDF is rendered from stored data only.
- **Reasoning:** accuracy, reproducibility, safety.

## D11 — One step per branch, following `phases/` · **Decided** (2026-12-05)
- **Context:** the work spans many sessions and agents. Context must not leak between steps, and nothing should be invented.
- **Decision:** implementation is split into the self-contained step files in `phases/`. Each step is one branch (`v3/p<phase>-<step>-<slug>`) and one PR, starting from `main` after its dependencies are merged. Shared names and values live only in `CONVENTIONS.md`.
- **Reasoning:** small reviewable PRs; any session can start from the step file alone.
- **Trade-offs:** some repetition across step files (code standards, read-first lists).

## D12 — The v2 audit baseline is `main`@60f77e4 · **Decided** (2026-12-05)
- **Context:** v2 work was done on `Refurbishing_project`.
- **Finding:** `Refurbishing_project`@77a7bf8 is an ancestor of `main`@60f77e4; the only difference is 5 later commits touching `README.md`. No merge was needed. The branch is kept, not deleted.
- **Decision:** all v3 work branches from `main`.

## Open questions

| # | Question | Needed by |
|---|---|---|
| O1 | WEMWBS/SWEMWBS licence registration: do it, or drop the well-being route? **Default: dropped from v3.0** unless the licence is registered before step 1.5 starts. | Step 1.5 |
| O2 | ~~Fly.io vs. Railway~~ Resolved by D7: Fly.io | — |
| O3 | Helpline region default (India-first vs. locale detection). Default if not decided: India first, with a manual region selector. | Step 2.2 |
| O4 | Keep BART after the benchmark? | Step 3.3 |
| O5 | Custom domain name. Default if not decided: use the free `*.vercel.app` URL. | Step 5.2 |
