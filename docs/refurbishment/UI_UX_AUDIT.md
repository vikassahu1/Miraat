# UI/UX Audit & Redesign Plan

> Basis: every template, partial, JS file and CSS file was read. **The app was not run during the audit**, so there are no live screenshots yet. Step 0.1 (`phases/phase-0/0.1-*.md`) captures desktop + mobile screenshots of each screen into `docs/refurbishment/screenshots/before/`, and this document should be re-checked against them.

## 1. Cross-cutting problems found

| Area | Finding | Evidence |
|---|---|---|
| Design system | Three competing style sources: Tailwind utilities (`static/css/output.css`, committed), a 1,241-line `custom-styles.css` with ~105 hard-coded fonts/hex colours, and inline `<style>` blocks in `assess.html` and `results_workspace.html` | `static/css/`, templates |
| Layout consistency | `assess.html` is a standalone document (own `<head>`, no site nav); other pages extend `base.html` | `templates/assess.html` |
| Visual language | Stock photography (22 images, e.g. `man bg.jpg`, `buddha.jpg`), grid-paper background, mixed serif/sans/mono in one hero, sky-950 body with green-300 accents, `text-5xl md:text-7xl` hero | `homepage.html`, `base.html` |
| Navigation | 6 top-level items incl. a legacy "Help Chat"; the logout `<a>` has no href; mobile menu is duplicated markup | `base.html` |
| Feedback | `alert()` for auth gate, consent decline and errors; raw exception strings shown in chat | `assess.html:94`, `init_chat_interface.html:109`, `ui.py:131` |
| Loading | During a turn the textarea and button are *hidden* and replaced by a loader; no indication of what is happening or how many steps remain | `assess.html` scripts |
| Progress | No visible funnel stage, no turn count, no "why am I being asked this" | partials |
| Crisis | No crisis UI; crisis input produces "Error: 422 …" | `ui.py:128` |
| Trust | The consent modal is decent in content but stored in localStorage, re-shown inconsistently, and the language mixes "diagnostic"/"clinical" with "screening" | `init_chat_interface.html` |
| Results | Four prose paragraphs; the score is buried in LLM text; no visual band; two PDF mechanisms (client html2pdf CDN + server reportlab) | `results_workspace.html`, `history.py` |
| Accessibility | Inputs without visible labels; colour-only states; no focus styles beyond defaults; full-screen `overflow:hidden` on `html, body` (breaks zoom/scroll on mobile); emoji used as icons in disclaimer | `assess.html` style block |
| Performance | HTMX + html2pdf loaded from CDNs; unoptimised JPEGs; Tailwind watch container in compose | templates, compose |

## 2. Frontend technology decision (D3)

| Criterion | HTMX rebuild | Next.js (App Router) |
|---|---|---|
| Existing code reuse | Templates reusable in principle, but they must be rewritten anyway (3 CSS systems) | None; clean start |
| Interactions wanted (stage progress via SSE, animated belief/progress, one-question-at-a-time forms with keyboard nav, optimistic UI, resume session) | Possible with HTMX extensions + Alpine, but it gets ad-hoc | Natural fit; mature component ecosystem (shadcn/ui, Radix for a11y primitives) |
| Backend impact | Can keep server-rendered partials | Forces a clean typed JSON API, which the eval harness and the security fixes need anyway |
| Effort | ~1.5–2 weeks | ~2.5–3 weeks |
| Hosting | One service | Two (Vercel free + backend). Same-origin via Next rewrites |
| Career signal | Neutral | Positive for AI Product Engineer / FDE (typed client, product UX) |
| Maintainability | Good if disciplined | Good; type-checked contract generated from OpenAPI |

**Recommendation: Next.js (TypeScript, App Router, Tailwind v4, shadcn/ui + Radix, TanStack Query, generated OpenAPI client).**
- Client components only for the app flow, so there is no SSR data-fetching complexity.
- Marketing pages (landing, about) are static.
- If the timeline slips, the same JSON API can back an HTMX UI, so the decision isn't a trap.

## 3. Design direction

- **Tone:** calm, plain, trustworthy. Closer to a well-designed public-health service (NHS digital service manual) than a "wellness" brand.
- **Palette:**
  - Neutral base (stone/zinc), one accent (deep teal), semantic colours for bands (neutral → amber → rose) used sparingly with text labels.
  - Never colour-only. Dark mode supported via tokens.
- **Type:** one sans family (Inter or system UI stack). Scale 12/14/16/18/20/24/30/36. Body 16–18 px, line-height 1.6, max 68ch.
- **Spacing:** 4-px base scale; generous whitespace; 8/12/16 radius tokens.
- **Imagery:** no stock photos. Simple abstract illustration or none. Iconography from Lucide.
- **Motion:** subtle (150–250 ms), respects `prefers-reduced-motion`.
- **Voice:** second person, short sentences, no clinical labels for the user ("Your answers suggest moderate symptoms of anxiety", never "You have GAD").

**Inspiration (patterns, not visuals to copy):**
- NHS digital service manual (health content, question pages): https://service-manual.nhs.uk/design-system
- GOV.UK "one thing per page" question pattern: https://design-system.service.gov.uk/patterns/question-pages/
- shadcn/ui components: https://ui.shadcn.com
- Radix accessibility primitives: https://www.radix-ui.com/primitives
- Typeform-style one-question-at-a-time flow (interaction pattern)
- Linear / Vercel (restraint, typography, empty and loading states)

## 4. Proposed user journey

```
Landing → "Start a private check-in" → Consent & how it works (1 screen) →
Describe (free text, with examples) → Clarifying questions (≤6, with stage progress) →
[Crisis screen at any point if risk detected] →
Questionnaire (one item per screen, back/next, progress n/N) →
Results (score + band + what it means + next steps + resources) →
Optional: save to account / download PDF / delete now
```

Anonymous by default; account prompt only at "save".

## 5. Screen-by-screen redesign

### 5.1 Landing (`/`; was `homepage.html`)
- **Current problem:** stock-photo hero with oversized mixed-font headline; three feature cards with photos and scroll-overflow text; "Help Chat" promoted; no statement of what Miraat is or isn't.
- **Proposed design:**
  - Single-column hero: plain headline ("Find the right mental-health questionnaire in a few minutes"), one-line non-diagnostic statement, primary CTA, secondary "How it works".
  - A 3-step explainer.
  - Privacy summary (what's stored, for how long).
  - "Built with" section linking to the eval report (portfolio audience).
  - Footer with helplines.
- **Components:** Hero, StepList, PrivacyCard, Footer, GetHelpButton.
- **Interaction:** CTA creates an anonymous session and routes to consent.
- **Responsive:** single column < 768 px; 2-column privacy/how-it-works ≥ 1024 px.
- **Complexity:** Low.

### 5.2 Consent & how it works (`/start`; was the modal in `init_chat_interface.html`)
- **Current problem:** a modal on top of the chat, stored in localStorage, server assumes consent; `alert()` on decline.
- **Proposed design:**
  - A full page with three short sections: what happens, what we store and for how long, what this is not (not diagnosis, not crisis care).
  - Checkbox + "Continue". Decline returns to landing with no alert.
  - Consent is recorded server-side (`consent_version`, timestamp).
- **Components:** Checklist, Callout (info), Button.
- **Interaction:** keyboard-only operable; focus starts on the heading.
- **Responsive:** single column, sticky CTA on mobile.
- **Complexity:** Low.

### 5.3 Describe + Conversation (`/check-in`; was `assess.html` + chat partials)
- **Current problem:** chat bubbles with a hidden input while loading; no progress; no explanation of why questions are asked; errors shown raw; `overflow:hidden` page.
- **Proposed design:**
  - Focused, chat-like layout, max-width 720 px.
  - Top **StageProgress**: "Understanding → Clarifying (2 of up to 6) → Questionnaire → Results".
  - The input stays visible and disabled while processing.
  - A **status line driven by SSE stage events** ("Checking in on safety…", "Understanding what you shared…", "Writing the next question…").
  - Each assistant question has a "Why this question?" disclosure, showing the probe dimension in plain words. It never shows category probabilities to the end user.
  - An optional **developer panel** (toggle `?debug=1`, demo only) shows belief bars, model, latency and cost per turn. This is very valuable for interviews.
  - Suggested starter prompts on an empty state.
  - "I'd rather not answer" and "Skip" options.
  - Draft text survives refresh (session resume).
- **Components:** StageProgress, MessageList, Message (assistant/user), Composer (autosize textarea, char counter, Enter to send / Shift+Enter newline), StatusLine (aria-live polite), WhyThisQuestion (Disclosure), DebugPanel, InlineError (retry button).
- **Interaction:** optimistic append of the user message; on failure the message shows a "retry" state; idempotency key per send.
- **Responsive:** full-height on mobile using `dvh`; the composer is sticky above the keyboard; the debug panel becomes a bottom sheet.
- **Complexity:** High.

### 5.4 Crisis screen (new; overlay route `/check-in/support`)
- **Current problem:** doesn't exist.
- **Proposed design:**
  - Calm full-screen panel, fixed reviewed copy, region-aware helplines with tap-to-call, "I'm safe right now — show me resources" and "End session".
  - No questionnaire continuation.
- **Components:** CrisisPanel, HelplineCard (tel: links), Button.
- **Interaction:** focus moved to the heading; announced via `role="alertdialog"` semantics where appropriate; cannot be triggered off by the LLM once on.
- **Responsive:** single column; numbers large and tappable.
- **Complexity:** Low–Medium (copy review matters more than code).

### 5.5 Questionnaire (`/check-in/questionnaire`; was `assessment_workspace.html`)
- **Current problem:** all items on one long page of radio groups; values post as raw option ids; no progress; no instrument attribution.
- **Proposed design:**
  - One item per screen (GOV.UK pattern) with the instrument's **exact** stem ("Over the last 2 weeks, how often have you been bothered by…") persistent above the item.
  - Large radio cards; Back/Next; progress "4 of 9".
  - Review page before submit.
  - Instrument name + citation in the footer.
- **Components:** QuestionCard, RadioCardGroup (Radix), ProgressBar, ReviewList.
- **Interaction:** number keys 1–n select an option, Enter goes Next; answers are autosaved per item (server); PHQ-9 item 9 triggers the support panel on results.
- **Responsive:** cards stack full-width on mobile; thumb-reachable Next.
- **Complexity:** Medium.

### 5.6 Results (`/check-in/results`; was `results_workspace.html`)
- **Current problem:** four LLM paragraphs, score buried, "AI psychologist" tone, inline CSS, two PDF paths.
- **Proposed design:**
  - Top **ScoreCard**: instrument, score / max, band label, a band scale showing where the score sits, and one templated sentence on what the band means.
  - "What you shared" (optional, short, grounded reflection).
  - "Suggested next steps" (templated per band).
  - "Resources" (helplines).
  - "About this result" (non-diagnostic statement, instrument citation).
  - Actions: Download PDF (server-rendered from stored data), Save to account, Delete now, Start over.
- **Components:** ScoreCard, BandScale, Section, ResourceList, ActionBar.
- **Interaction:** the PDF is generated from stored results only (no new LLM calls).
- **Responsive:** single column; ActionBar sticky bottom on mobile.
- **Complexity:** Medium.

### 5.7 Account (sign up / sign in) (`/account`; was `login.html`, 297 lines)
- **Current problem:** username-based login, demographics collected, token in localStorage.
- **Proposed design:**
  - Minimal email + password form; offered only at save time or from the nav.
  - Claims the current anonymous session.
  - No age or gender fields (not needed).
- **Components:** Form, Field (label, hint, error), PasswordInput.
- **Interaction:** inline validation; generic error copy.
- **Responsive:** centered card; full width on mobile.
- **Complexity:** Low.

### 5.8 History (`/history`; was `history.html`)
- **Current problem:** fetched by username (IDOR); minimal list; delete via unauthenticated API.
- **Proposed design:**
  - Table/list of past results (date, instrument, band). Row actions: view, PDF, delete (confirm dialog).
  - Empty state explaining that results appear here only if saved.
  - "Delete all my data" in settings.
- **Components:** DataList, EmptyState, ConfirmDialog.
- **Responsive:** list cards on mobile, table ≥ 768 px.
- **Complexity:** Low–Medium.

### 5.9 Helplines (`/help`; was `helplines.html`)
- **Current problem:** a JSON dump rendered as cards; region not prioritised.
- **Proposed design:** region selector (default from `Accept-Language`/manual), emergency number first, verified-on date per entry.
- **Components:** HelplineCard, Select.
- **Complexity:** Low.

### 5.10 About / How it works (`/about`)
- **Current problem:** marketing copy plus images.
- **Proposed design:**
  - Honest explanation of the pipeline (with the architecture diagram), what's evaluated and what isn't, and a link to the eval report and GitHub.
  - This page serves the hiring-manager audience.
- **Complexity:** Low.

### 5.11 Help Chat (`/chatbot`)
- **Decision:** **remove** (D8). It shared state across users, has no safety gate and dilutes the product. Possibly revisited as P2.

## 6. Component inventory (design system)

Tokens (colour, type, space, radius, shadow, motion).

**Primitives** (shadcn/Radix): Button, Link, Input, Textarea, Checkbox, RadioGroup, Dialog, Disclosure, Tooltip, Toast, Skeleton.

**Product components:** AppShell (header with GetHelpButton), StageProgress, MessageList/Message, Composer, StatusLine, WhyThisQuestion, QuestionCard, RadioCardGroup, ProgressBar, ScoreCard, BandScale, CrisisPanel, HelplineCard, EmptyState, InlineError, DebugPanel.

All are documented in a `/design` route (demo only), Storybook-lite.

## 7. Responsive and accessibility requirements

- Breakpoints 640/768/1024. Test viewports 360×740, 768×1024, 1440×900.
- **WCAG 2.2 AA:**
  - contrast ≥ 4.5:1 for text;
  - visible focus;
  - target size ≥ 24 px;
  - labels for all inputs;
  - `aria-live` for status updates;
  - no keyboard traps;
  - respects reduced motion;
  - zoom to 200% without horizontal scroll.
- Automated: `@axe-core/playwright` in E2E, and Lighthouse CI on landing, check-in and results (a11y ≥ 95, perf ≥ 85 mobile).
- Manual: a keyboard-only run and a VoiceOver pass on the check-in flow, recorded in the PR.

## 8. Acceptance for the UI phase

- Before/after screenshots for all screens.
- E2E: happy path, crisis on turn 1, crisis on turn 3, PHQ-9 item 9, resume after refresh, delete data. All pass on mobile and desktop viewports.
- Lighthouse and axe thresholds met in CI.
- No `alert()`, no raw error text, no stock imagery.
