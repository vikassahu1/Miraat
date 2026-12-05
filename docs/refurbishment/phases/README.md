# Implementation steps

Each file in this folder is **one step = one branch = one pull request**. A step file contains everything needed to implement it: why, what to read, scope, tasks, files, tests and the "done" checklist. You don't need context from other steps beyond what the file names.

## How to run a step

1. Open `docs/refurbishment/STATUS.md` and pick the "Next step" (or any step whose "Depends on" steps are all merged).
2. Update `main` and create the branch named in the step file: `git checkout main && git pull && git checkout -b <branch>`.
3. Start a fresh Claude session and say: *"Implement `docs/refurbishment/phases/phase-N/<file>.md`."*
4. Review the changes and check every "Done when" item.
5. Make sure `STATUS.md` was updated.
6. Commit, push and open the PR yourself, or ask Claude to do it in that moment.
7. After merge, start the next step from an updated `main`.

## Rules for every step

- Names, ids, constants, paths and env vars come only from `../CONVENTIONS.md`.
- Don't do work that belongs to another step. If something is missing, stop and ask.
- If the step file and the real code disagree, stop and ask.
- Never commit, push or open a PR unless the owner asks at that moment.

## Dependency graph

```mermaid
flowchart LR
  s01[0.1] --> s03[0.3]
  s01 & s02[0.2] & s03 --> s11[1.1] --> s12[1.2] --> s13[1.3]
  s13 --> s14[1.4] --> s16[1.6]
  s13 --> s15[1.5]
  s15 & s16 --> s17[1.7] --> s21[2.1]
  s21 --> s22[2.2] & s23[2.3] & s25[2.5]
  s23 --> s24[2.4]
  s22 & s23 & s24 --> s26[2.6] --> s27[2.7]
  s23 --> s31[3.1]
  s31 & s27 --> s32[3.2] --> s33[3.3]
  s27 --> s41[4.1] --> s42[4.2] & s43[4.3] & s44[4.4] & s45[4.5]
  s42 & s43 & s44 & s45 --> s46[4.6]
  s46 & s33 --> s51[5.1] --> s52[5.2] --> s61[6.1]
```

## All steps

| Id | File | Title | Depends on | Parallel with | Size |
|---|---|---|---|---|---|
| 0.1 | `phase-0/0.1-run-v2-and-screenshots.md` | Run v2, before-screenshots, remove false README claims | — | 0.2 | S |
| 0.2 | `phase-0/0.2-characterisation-tests.md` | Characterisation tests (scoring, IDOR, tampering) | — | 0.1 | S |
| 0.3 | `phase-0/0.3-baseline-numbers.md` | Baseline run script and v2 numbers | 0.1 | 0.2 | S |
| 1.1 | `phase-1/1.1-tooling-and-ci.md` | Tooling, test layout, CI | 0.1, 0.2, 0.3 | — | S |
| 1.2 | `phase-1/1.2-remove-legacy.md` | Remove legacy surface | 1.1 | — | S |
| 1.3 | `phase-1/1.3-app-factory-settings-logging.md` | App factory, settings, logging | 1.2 | — | M |
| 1.4 | `phase-1/1.4-db-models-alembic-crypto.md` | DB models, Alembic, crypto | 1.3 | 1.5 | M |
| 1.5 | `phase-1/1.5-instrument-registry-scoring.md` | Instrument registry and scoring | 1.3 | 1.4 | M |
| 1.6 | `phase-1/1.6-sessions-auth-purge.md` | Sessions, auth, purge | 1.4 | 1.5 | L |
| 1.7 | `phase-1/1.7-state-machine-and-api-v1.md` | State machine and JSON API | 1.5, 1.6 | — | L |
| 2.1 | `phase-2/2.1-llm-client.md` | LLM client, replay, pricing, decision log | 1.7 | — | M |
| 2.2 | `phase-2/2.2-safety-gate.md` | Safety gate and crisis | 2.1 | 2.3, 2.5 | M |
| 2.3 | `phase-2/2.3-evidence-belief-policy.md` | Evidence, belief, policy | 2.1 | 2.2, 2.5 | L |
| 2.4 | `phase-2/2.4-question-writer.md` | Question writer | 2.3 | 2.5 | S |
| 2.5 | `phase-2/2.5-report.md` | Report and PDF | 2.1 | 2.2–2.4 | S |
| 2.6 | `phase-2/2.6-reliability.md` | Reliability | 2.2, 2.3, 2.4 | 2.5 | M |
| 2.7 | `phase-2/2.7-sse-tracing-api-v1.md` | SSE, tracing, freeze API | 2.6 | 3.1 | M |
| 3.1 | `phase-3/3.1-eval-dataset-simulator.md` | Eval dataset and simulator | 2.3 | 2.4–2.7 | M |
| 3.2 | `phase-3/3.2-eval-harness.md` | Eval harness and CI gates | 3.1, 2.7 | 4.x | M |
| 3.3 | `phase-3/3.3-benchmark-and-report.md` | Benchmark, D4, eval report | 3.2 | 4.x | M |
| 4.1 | `phase-4/4.1-nextjs-scaffold-design-system.md` | Next.js scaffold and design system | 2.7 | 3.x | M |
| 4.2 | `phase-4/4.2-landing-consent-about-help.md` | Landing, consent, about, help | 4.1 | 4.3–4.5 | M |
| 4.3 | `phase-4/4.3-check-in-conversation-crisis-debug.md` | Check-in, crisis, debug panel | 4.1 | 4.2, 4.4, 4.5 | M |
| 4.4 | `phase-4/4.4-questionnaire-results.md` | Questionnaire and results | 4.1 | 4.2, 4.3, 4.5 | M |
| 4.5 | `phase-4/4.5-account-history.md` | Account and history | 4.1 | 4.2–4.4 | M |
| 4.6 | `phase-4/4.6-a11y-e2e-remove-jinja.md` | A11y, E2E, remove Jinja | 4.2–4.5 | — | M |
| 5.1 | `phase-5/5.1-docker-fly-neon-cd.md` | Production deploy (backend) | 4.6, 3.3 | — | M |
| 5.2 | `phase-5/5.2-vercel-monitoring-demo-backups.md` | Vercel, monitoring, demo, backups | 5.1 | — | M |
| 6.1 | `phase-6/6.1-readme-docs-demo-resume.md` | README, docs, demo, resume | 5.2 | — | S |

Sizes: S = 1–2 days, M = 2–3 days, L = 3–4 days, at ~4 focused hours/day.

## Notes on the in-between states

- After 1.7 the old HTMX UI is deleted and the app is API-only until Phase 4. That is expected.
- 1.6 may break the v2 history and login pages; 1.7 removes them.
