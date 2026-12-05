# Miraat — The Plot So Far, and Where It's Going

**v1 (Nov–Dec 2024): a classifier with a form attached.**
A user typed how they felt, BART zero-shot guessed up to three disorders, and the matching questionnaires appeared. A separate LLM wrote a "solution". It worked as a demo of zero-shot classification and little else.

**v2 (2025): the conversational funnel.**
The idea that still defines Miraat appeared: don't show 16 questionnaires; have a short conversation that narrows down to the right one. BART seeded a belief state, a Gemini "judge" picked a winner after each answer, and a multiplicative update pushed one category past 90%. PII redaction, a crisis keyword list, Fernet encryption and history arrived. So did a lot of surface area: a legacy chatbot, two LLM stacks, three CSS systems, and a README full of numbers nobody measured.

**The audit (Dec 2026): what's actually there.**
The funnel idea is good. Underneath it:
- The LLM decides the route at temperature 1.0.
- The loop has no end condition.
- Crisis language after the first message goes unanswered.
- Anyone can delete anyone's history.
- Nearly every questionnaire is scored wrongly.
Nothing was measured, so nothing could be claimed.

**v3 (the third refurbishment): from impressive-sounding to trustworthy.**
The arc is deliberately unglamorous:

1. **Measure first.** Record what v2 really does, and prove the bugs with tests.
2. **Make it correct and safe.** Server-owned state, real authorisation, and a verified instrument registry with golden tests.
3. **Put the model in its place.** The LLM extracts evidence and words questions. Deterministic code owns the state machine, belief math, stopping, scoring and crisis handling. Every call is typed, versioned, traced and has a fallback.
4. **Prove it.** A reviewed synthetic eval set, a red-team set, a calibrated judge and CI gates. BART competes on the numbers to keep its place.
5. **Make it feel like a product.** A calm, accessible Next.js interface with visible progress, a real crisis screen and a debug panel that shows the machinery.
6. **Ship it.** A live URL, monitoring, backups and a monthly bill under the cost of a lunch.
7. **Tell the truth about it.** A README and resume built only from committed eval reports.

**The ending we're aiming for.**
A reviewer opens the link, tries a persona, watches the belief bars move in the debug panel, triggers the crisis path, then reads an eval report that says plainly what Miraat does, how well, at what cost, and what it does not prove.

Detailed steps live in `PLAN.md`.
