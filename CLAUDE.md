# Miraat

Adaptive mental-health screening app. It is a screening tool, not a diagnostic one.

## How I like answers

Short, in very simple words, as steps.

## Rules for every plan and coding task

These apply to tickets, plans and any code change.

**Clean code**
- Write very clean, readable code that looks written by a person who knows this codebase.
- Prefer the simple solution: clear names, small focused functions, no dead code, no debug logs left behind, no abstractions or options nobody asked for.
- Change only what the task needs. No unrelated refactors or reformatting.

**Comments**
- Comments must not read as AI generated. Add one only where the code can't explain itself, mostly the reason for something. Keep it short and plain, in the style of the surrounding file.
- No comments that narrate each line, describe the change just made or mention the ticket or plan. No banner dividers or emoji.

**Engineering and design**
- Don't trade good engineering practice or good design for brevity: handle errors and edge cases, validate input, check permissions, keep types strict and add tests the way nearby code does.
- Don't break existing patterns. Before writing, read how similar things are already done and follow that: structure, naming, data access, error handling and tests.
- Reuse existing components, helpers and packages before writing new ones.
- UI must match the codebase: that app's components, layout, spacing, typography, copy style and its loading, empty and error states.
- If a task seems to need a new pattern or dependency, ask me first.

**Commits**
- Never commit on your own. Don't commit, push or open a pull request unless I ask for it in that moment. Finishing a task or an approved plan is not that permission.

**Plans**
- Every plan includes a short "Code standards" section that repeats these rules, so whoever implements it keeps them in mind. This includes plans saved to files or handed to another agent.
- Name the existing files and patterns the implementation should follow.
- Don't plan automatic commit steps.

## What we are building

Miraat v3 is a third refurbishment of an existing app. The goal is a polished, safe, measured and publicly hosted AI product. It is for a portfolio, aimed at Applied AI Engineer roles for 2027. The point is to prove the work with evals, safety and a live demo, not to add many technologies.

Target in short:
- Server-side sessions (anonymous first, optional account).
- A narrow set of verified questionnaires (PHQ-9, GAD-7, PCL-5, AUDIT, DAST-10).
- The LLM only extracts evidence and words questions. Code owns the state machine, belief update, scoring and crisis handling.
- An eval set and CI gates.
- A Next.js frontend on the same origin as the backend.
- Deployed cheaply (Fly.io, Neon, Vercel).

## Start of every session

1. Read `docs/refurbishment/STATUS.md` to see what is merged and what the next step is.
2. Read `docs/refurbishment/phases/README.md` (how steps work, dependency graph).
3. Read the step file you are asked to implement, then every file listed in its "Read first".
4. Use names, ids, constants, paths and env vars only from `docs/refurbishment/CONVENTIONS.md`.
5. Check `docs/refurbishment/DECISIONS.md` before changing any architecture choice.
6. Look at the real code before trusting the docs. If the step file and the code disagree, stop and ask. Don't guess.
7. If a step's "Depends on" steps are not merged, say so before starting.

## While working

- One step per branch. Do only that step's work, even if you notice other things to fix; list them in STATUS instead.
- If a step needs something not in its file (a new dependency, endpoint, pattern), stop and ask.

## End of every session

- Update `docs/refurbishment/STATUS.md`: the step's status and date, "Next step", and a one-line session log entry.
- Add new decisions to `DECISIONS.md` as a new entry. Don't rewrite old ones.
- Don't mark a step Merged unless every "Done when" item is met and I agree.

## Project notes

- The refurbishment docs are in `docs/refurbishment/`. `PLAN.md` is the overview; the step files in `phases/` are the exact instructions.
- If a fact isn't in the code or the docs, say you don't know. Don't invent files, endpoints or numbers.
- Patterns approved in `DECISIONS.md` and `CONVENTIONS.md` (for example server-side sessions and the instrument registry) replace the old v2 patterns. For anything not covered there, follow the existing code.
- Never change questionnaire wording, scoring or cut-offs without checking the published source.
- Crisis handling must not depend on an LLM. Don't put raw user text in logs.
- Only write claims or numbers in docs that come from a committed eval report or a real measurement.
