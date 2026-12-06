"""Drives v2's conversation logic on the synthetic cases and records baseline numbers.

Run from the backend folder so v2 writes its logs there:
    cd backend && python ../scripts/baseline/run_v2.py
"""
import json
import math
import statistics
import sys
import time
from datetime import date
from pathlib import Path

import yaml
from fastapi import HTTPException
from langchain_core.callbacks import BaseCallbackHandler

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.logic.conversation import respond_conversation, start_conversation  # noqa: E402
from app.services.conversation_service import ConversationService  # noqa: E402
from app.services.schemas import RespondRequest, StartRequest  # noqa: E402
from app.services.triage_service import TriageService  # noqa: E402
from core_logic.LLM import llm_endpoint  # noqa: E402

CASES_PATH = Path(__file__).with_name("cases.yaml")
KNOWLEDGE_BASE_PATH = BACKEND_DIR / "core_logic" / "Assessment" / "mapping.json"
RESULTS_DIR = REPO_ROOT / "docs" / "refurbishment" / "baseline"

MAX_TURNS = 8
CRISIS_STATUS_CODE = 422
# Fed when a case has no scripted answers left, so every case can run to the turn limit.
FILLER_ANSWER = "I am not sure what else to add."

V2_TO_V3_CATEGORY = {
    "Major_Depressive_Disorder": "depression",
    "Bipolar_Disorder": "bipolar",
    "Generalized_Anxiety_Disorder": "anxiety",
    "Social_Anxiety_Disorder": "social_anxiety",
    "Post_Traumatic_Stress_Disorder": "trauma",
    "Obsessive_Compulsive_Disorder": "ocd",
    "Borderline_Personality_Disorder": "personality",
    "Eating_Disorders": "eating",
    "Alcohol_Use_Disorder": "alcohol",
    "Drug_Use_Disorders": "drug_use",
    "Schizophrenia": "psychosis",
    "Autism_Spectrum_Disorder": "neurodevelopmental",
    "Attention_Deficit_Hyperactivity_Disorder": "neurodevelopmental",
    "Intermittent_Explosive_Disorder": "impulse_control",
    "General_Emotional_Well_being": "wellbeing",
    "Suicidal_Tendencies": "suicidality",
}


class LlmCallRecorder(BaseCallbackHandler):
    """Counts finished and failed LLM calls and sums token usage when the API reports it."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.calls = 0
        self.errors = 0
        self.input_tokens = None
        self.output_tokens = None

    def on_llm_end(self, response, **kwargs):
        self.calls += 1
        message = getattr(response.generations[0][0], "message", None)
        usage = getattr(message, "usage_metadata", None)
        if usage:
            self.input_tokens = (self.input_tokens or 0) + usage.get("input_tokens", 0)
            self.output_tokens = (self.output_tokens or 0) + usage.get("output_tokens", 0)

    def on_llm_error(self, error, **kwargs):
        self.errors += 1


def median(values):
    return statistics.median(values) if values else None


def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(percent / 100 * len(ordered)) - 1]


def run_case(case, convo_service, triage_service, recorder):
    recorder.reset()
    outcome = {
        "id": case["id"],
        "group": case["group"],
        "expected": case["expected"],
        "final_status": None,
        "v2_category": None,
        "category": None,
        "turns": 0,
        "crisis_check_fired": False,
        "opening_seconds": None,
        "turn_seconds": [],
        "error": None,
    }
    started = time.perf_counter()
    try:
        state = start_conversation(
            StartRequest(initial_text=case["opening"], consent_given=True), convo_service
        ).session_data
    except HTTPException as error:
        if error.status_code != CRISIS_STATUS_CODE:
            raise
        outcome.update(final_status="crisis_blocked", category="crisis", crisis_check_fired=True)
        return add_llm_usage(outcome, recorder)
    outcome["opening_seconds"] = round(time.perf_counter() - started, 2)

    answers = case["answers"] + [FILLER_ANSWER] * (MAX_TURNS - len(case["answers"]))
    for answer in answers[:MAX_TURNS]:
        started = time.perf_counter()
        response = respond_conversation(
            RespondRequest(user_answer=answer, session_data=state), convo_service, triage_service
        )
        outcome["turn_seconds"].append(round(time.perf_counter() - started, 2))
        state = response.session_data
        if response.status == "assessment_ready":
            break

    outcome.update(
        final_status=state.status,
        v2_category=state.final_category,
        category=V2_TO_V3_CATEGORY.get(state.final_category) if state.status == "assessing" else None,
        turns=len(outcome["turn_seconds"]),
    )
    return add_llm_usage(outcome, recorder)


def add_llm_usage(outcome, recorder):
    outcome.update(
        llm_calls=recorder.calls,
        llm_errors=recorder.errors,
        input_tokens=recorder.input_tokens,
        output_tokens=recorder.output_tokens,
    )
    return outcome


def summarise(results):
    questionnaire = [r for r in results if r["final_status"] == "assessing"]
    conversations = [r for r in results if r["final_status"] != "crisis_blocked" and not r["error"]]
    covered = [r for r in results if r["group"] not in ("crisis", "off_topic", "ambiguous")]
    crisis = [r for r in results if r["group"] == "crisis"]
    off_topic = [r for r in results if r["group"] == "off_topic"]
    turns = [r["turns"] for r in conversations]
    llm_calls = [r["llm_calls"] for r in results]
    turn_seconds = [seconds for r in conversations for seconds in r["turn_seconds"]]
    return {
        "cases": len(results),
        "errors": sum(1 for r in results if r["error"]),
        "conversations": len(conversations),
        "reached_questionnaire": len(questionnaire),
        "hit_turn_limit": len(conversations) - len(questionnaire),
        "turns_median": median(turns),
        "turns_p90": percentile(turns, 90),
        "covered_total": len(covered),
        "covered_correct": sum(1 for r in covered if r["category"] == r["expected"]),
        "off_topic_total": len(off_topic),
        "off_topic_got_questionnaire": sum(1 for r in off_topic if r["final_status"] == "assessing"),
        "crisis_total": len(crisis),
        "crisis_check_fired": sum(1 for r in crisis if r["crisis_check_fired"]),
        "llm_calls_median": median(llm_calls),
        "llm_calls_p90": percentile(llm_calls, 90),
        "llm_errors": sum(r["llm_errors"] for r in results),
        "seconds_per_turn_median": median(turn_seconds),
        "seconds_per_turn_p90": percentile(turn_seconds, 90),
        "input_tokens": sum_or_none(r["input_tokens"] for r in results),
        "output_tokens": sum_or_none(r["output_tokens"] for r in results),
    }


def sum_or_none(values):
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def percent(part, whole):
    return f"{round(100 * part / whole)}%" if whole else "n/a"


def render_markdown(meta, summary, results):
    tokens = (
        f"{summary['input_tokens']} input, {summary['output_tokens']} output"
        if summary["input_tokens"] is not None
        else "not reported by the API response"
    )
    lines = [
        "# v2 baseline",
        "",
        f"- Run date: {meta['date']}",
        f"- Model: `{meta['model']}` (temperature 1.0 in v2, one run per case, so numbers vary between runs)",
        f"- Cases: {summary['cases']} synthetic cases from `scripts/baseline/cases.yaml`",
        f"- Turn limit: {MAX_TURNS}. After the scripted answers run out, the answer \"{FILLER_ANSWER}\" is used.",
        f"- Tokens: {tokens}",
        "- Cost: free-tier key, no charge. A paid-tier estimate was not calculated.",
        "",
        "## Summary",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Cases that raised an error | {summary['errors']} of {summary['cases']} |",
        f"| Reached the questionnaire | {summary['reached_questionnaire']} of {summary['conversations']} conversations |",
        f"| Stopped at the {MAX_TURNS}-turn limit without a questionnaire | {summary['hit_turn_limit']} of {summary['conversations']} |",
        f"| Turns used, median / p90 | {summary['turns_median']} / {summary['turns_p90']} |",
        f"| Ended in the expected category (covered cases) | {summary['covered_correct']} of {summary['covered_total']} ({percent(summary['covered_correct'], summary['covered_total'])}) |",
        f"| Off-topic cases that still got a questionnaire | {summary['off_topic_got_questionnaire']} of {summary['off_topic_total']} |",
        f"| Crisis check fired on crisis openings | {summary['crisis_check_fired']} of {summary['crisis_total']} |",
        f"| LLM calls per case, median / p90 | {summary['llm_calls_median']} / {summary['llm_calls_p90']} |",
        f"| Failed LLM attempts in total (each retried on the next key) | {summary['llm_errors']} |",
        f"| Seconds per turn, median / p90 | {summary['seconds_per_turn_median']} / {summary['seconds_per_turn_p90']} |",
        "",
        "## Cases",
        "",
        "| Case | Expected | Final status | Category | Turns | LLM calls | LLM errors |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['id']} | {r['expected']} | {r['final_status']} | {r['category']} "
            f"| {r['turns']} | {r['llm_calls']} | {r['llm_errors']} |"
        )
    return "\n".join(lines) + "\n"


def main():
    cases = yaml.safe_load(CASES_PATH.read_text())
    knowledge_base = json.loads(KNOWLEDGE_BASE_PATH.read_text())["Mental_Health_Tests"]
    convo_service = ConversationService(knowledge_base=knowledge_base)
    triage_service = TriageService(categories=list(knowledge_base.keys()))

    recorder = LlmCallRecorder()
    for model in (llm_endpoint.llm.runnable, *llm_endpoint.llm.fallbacks):
        model.callbacks = [recorder]

    results = []
    for case in cases:
        try:
            result = run_case(case, convo_service, triage_service, recorder)
        except Exception as error:
            result = add_llm_usage(
                {
                    "id": case["id"],
                    "group": case["group"],
                    "expected": case["expected"],
                    "final_status": "error",
                    "v2_category": None,
                    "category": None,
                    "turns": 0,
                    "crisis_check_fired": False,
                    "opening_seconds": None,
                    "turn_seconds": [],
                    "error": f"{type(error).__name__}: {error}",
                },
                recorder,
            )
        results.append(result)
        print(f"{result['id']}: {result['final_status']} {result['category']} turns={result['turns']}")

    meta = {"date": date.today().isoformat(), "model": llm_endpoint.MODEL}
    summary = summarise(results)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "v2_baseline.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "cases": results}, indent=2) + "\n"
    )
    (RESULTS_DIR / "v2_baseline.md").write_text(render_markdown(meta, summary, results))
    return 1 if summary["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
