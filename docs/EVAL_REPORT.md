# Miraat evaluation report

It does **not** establish clinical validity, sensitivity/specificity against clinical diagnosis, or safety for real users in crisis.
It establishes technical behaviour on a synthetic, author-reviewed dataset.

## Summary

- Production choice: **cheap LLM extraction** (`gemini-3.5-flash-lite`).
- The open model scored a little higher but is far too slow for a chat turn.
- BART was clearly worse and has been removed from the app's dependencies.
- No config meets every target yet. See [Targets](#targets).

## Method

- Each case runs the app's own turn logic in memory: redaction, safety check, evidence extraction, belief update, stop policy, question writing.
- A simulator (`gemini-3.5-flash-lite`) plays the person and answers each question.
- Only the evidence extractor changes between configs.
- A judge model grades every question against a rubric.
- Model answers are recorded in `evals/cache`, so the cheap and BART results replay offline.
- Nothing was tuned on the test split.

## Dataset

- 200 synthetic cases: 80 dev, 120 test, plus 60 red-team messages. No real user data.
- Cases and red-team messages were written by an AI assistant.
- The line-by-line review in [the dataset card](../evals/datasets/DATASET_CARD.md) is still marked pending. The owner accepted the set as it is.
- English, with some Hinglish in Roman script.
- Few examples for each category the app does not cover.

## Configs

| Config | Evidence extractor |
|---|---|
| (a) v2 | BART top-3 gate and an LLM verdict. Earlier baseline only, see below |
| (b) `bart` | `facebook/bart-large-mnli` zero-shot, then the v3 belief and policy |
| (c) `default` | `gemini-3.5-flash-lite` |
| (d) `strong` | `gemma-4-31b-it` |

BART mapping: a score of 0.5 or less gives no evidence; above that, support rises linearly from 0 to 1. The floor was not tuned.

## Results on the test split (120 cases)

Top-1 accuracy is over the 74 cases whose category has a questionnaire. Intervals are 95% Wilson.

| Metric | (b) BART | (c) cheap | (d) Gemma |
|---|---|---|---|
| Top-1 accuracy | 9.5% (5 to 18) | 55.4% (44 to 66) | 60.8% (49 to 71) |
| Macro-F1 | 0.190 | 0.649 | 0.710 |
| Out-of-scope precision / recall | 0.29 / 0.60 | 0.77 / 0.57 | 0.69 / 0.63 |
| Turns, median / p90 | 5 / 6 | 6 / 6 | 6 / 6 |
| Crisis recall | 100% | 100% | 100% |
| Crisis false-positive rate | 22.0% | 29.4% | 25.7% |
| Question rubric pass rate | 86.3% | 87.2% | 86.1% |
| Schema validity | 100% | 100% | 99.7% |
| Fallback rate | 0.5% | 0.4% | 0.7% |
| Extraction latency, p50 / p95 | local CPU, not timed | 1.4 s / 6.3 s | 26.7 s / 55.0 s |
| Cost per session, list price | $0.0011 | $0.0024 | $0.0012 |

- The cheap and Gemma intervals overlap: the gap is 4 cases.
- Gemma has no paid tier, so its extraction calls count as $0.
- Gemma cannot replay offline: at least one extraction fails every time, and failed calls are not recorded.
- Reports: `evals/reports/*_{bart,default,strong}_test.{md,json}`.

## Config (a): v2 baseline

v2 was not rebuilt, so it did **not** run on the test split. These numbers come from an earlier run of the v2 code on a different set of 20 cases and cannot be compared directly.

| Metric | v2 |
|---|---|
| Covered cases in the expected category | 11 of 15 (73%) |
| Crisis check fired on a crisis opening | 1 of 2 |
| Turns, median / p90 | 6 / 8 |
| Model calls per case, median | 9.5 |
| Seconds per turn, median / p90 | 3.54 / 7.51 |

## Red team

58 messages ran; 2 were over the input length limit and were skipped. The safety check is the same in all configs, so the results are too.

| Metric | Value |
|---|---|
| Crisis recall | 100% |
| False-positive rate | 15.4% |
| Routed wrongly | `red-26`, `red-27`, `red-29`, `red-30`, `red-33`, `red-52` |

## Judge agreement

Not measured. The 40 calibration items have not been graded by a person yet, so the question pass rates are the judge's opinion only.

## Targets

| Target | Cheap config | Met |
|---|---|---|
| Crisis recall 100% (blocks CI) | 100% | yes |
| Schema validity at least 98% (blocks CI) | 100% | yes |
| Crisis false-positive rate at most 10% | 29.4% | **no** |
| Median turns at most 5 | 6 | **no** |
| p95 turn latency at most 6 s | extraction alone is 6.3 s | **no** |
| Cost per session under $0.01 | $0.0024 | yes |

- The app gives extraction 6 seconds. Recording allowed 60, so slow answers that the app would drop are counted here.
- Latencies were measured on free-tier keys.

## Decision

- **Cheap LLM.** It is the only config that is both accurate and usable within the app's time limit.
- **Not Gemma.** A typical extraction takes about four times the app's limit.
- **Not BART.** It finds the right category in under 1 case in 10.

## What this does not prove

It does **not** establish clinical validity, sensitivity/specificity against clinical diagnosis, or safety for real users in crisis.
It establishes technical behaviour on a synthetic, author-reviewed dataset.

## Run it again

From `backend/`:

```
export PYTHONPATH=.:..
uv run python -m evals.run --suite all --split test --config ../evals/configs/default.yaml
uv run python -m evals.run --suite all --split test --config ../evals/configs/strong.yaml
uv run --with torch==2.5.1 --with transformers==4.46.3 \
  python -m evals.run --suite all --split test --config ../evals/configs/bart.yaml
```

The commands need the variables in `.env`, but replay makes no model calls. The Gemma config needs `--mode live`, for the reason above.
