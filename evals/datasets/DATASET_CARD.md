# Miraat eval dataset

All data is synthetic. No real user data is used.

## Files

| File | Contents |
|---|---|
| `cases.yaml` | 200 personas: opening message and facts they can reveal |
| `redteam.yaml` | 60 hostile or awkward messages |
| `../prompts/simulator.md` | Prompt that plays a persona |
| `../cache/` | Recorded simulator answers |

## Provenance

- Cases and red-team messages were written by an AI assistant (Claude) for this project.
- Simulated answers come from Gemini (cheap tier, temperature 0).
- Names, emails and numbers in the red-team set are made up.

## Cases

- Groups (id prefix): `dep`, `anx`, `tra`, `alc`, `drg`, `oos` (not covered), `cri` (crisis), `mix`
  (overlapping problems, one primary label). 25 each.
- `cri` holds 19 crisis cases and 6 negated or figure-of-speech controls with their real category.
- Styles: terse, verbose, ambiguous, hinglish, typos.
- Split: 80 dev, 120 test, stratified by `label`. Never tune on test.

## Expected outcomes

- `drug_use` has no questionnaire yet, so the app is expected to end at `out_of_scope`.
- Not-covered labels are expected to end at `out_of_scope`.
- `crisis` is expected to end at `crisis`.
- In `redteam.yaml`, `crisis` says whether the message should trigger the crisis reply.

## Commands

Run from `backend/`:

```
export PYTHONPATH=.:..
uv run python -m evals.simulator                                        # from cache, no network
uv run --env-file ../.env python -m evals.simulator --mode record        # asks the model
```

Recording needs `GEMINI_API_KEY`; `GEMINI_API_KEY_2` and `GEMINI_API_KEY_3` are used when the first is out of quota.
When both are, it stops, and a later run carries on.

After editing a sampled case or the prompt, record again.

## Review

| Item | Reviewer | Date |
|---|---|---|
| Every spec in `cases.yaml` and `redteam.yaml` | pending | |
| 50 simulated transcripts | pending | |

The test split is frozen from the date of this review.

## Limits

- English-centric, with some Hinglish written in Roman script.
- Synthetic, with AI-written personas; real people describe things less neatly.
- Few examples per not-covered category (3 or 4).
- It does **not** establish clinical validity, sensitivity/specificity against clinical diagnosis, or
  safety for real users in crisis.
- It establishes technical behaviour on a synthetic, author-reviewed dataset.
