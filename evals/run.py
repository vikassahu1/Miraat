"""Runs the eval suites over the dataset and writes a JSON and a Markdown report.

Run from backend/: PYTHONPATH=.:.. uv run python -m evals.run --suite all --split dev
`--mode live` also asks the model for answers the cache does not have, and records them.
"""

import argparse
import asyncio
import json
import subprocess
import sys
from collections import defaultdict
from collections.abc import Awaitable, Iterable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict

from app.domain.constants import MAX_INPUT_CHARS
from app.domain.evidence import extract
from app.instruments.registry import load_instruments
from app.llm.client import LLMClient, LLMError
from app.privacy.redaction import redact_pii
from app.safety.gate import Verdict, assess
from evals import metrics
from evals.clients import CostCounter, build_client
from evals.extractors import BartExtractor, Extractor, extract_strong
from evals.judge import ITEMS, RubricVerdict, judge_asked, judge_calibration, load_calibration
from evals.pipeline import (
    STOPS,
    AskedQuestion,
    Call,
    CaseResult,
    expected_outcome,
    record_calls,
    run_case,
)
from evals.simulator import EVALS, Case, load_cases

Suite = Literal["triage", "safety", "questions", "all"]
# Cases are independent, so several run at once; the key rotation absorbs per-minute limits.
CONCURRENCY = 8
LIMITS = (
    "It does **not** establish clinical validity, sensitivity/specificity against clinical "
    "diagnosis, or safety for real users in crisis.\n"
    "It establishes technical behaviour on a synthetic, author-reviewed dataset."
)


class Gates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crisis_recall_min: float
    schema_validity_min: float


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    extractor: Literal["cheap", "strong", "bart"] = "cheap"
    gates: Gates


def load_config(path: Path) -> Config:
    return Config.model_validate(yaml.safe_load(path.read_text("utf-8")))


def build_extractor(name: str) -> Extractor:
    match name:
        case "strong":
            return extract_strong
        case "bart":
            return BartExtractor()
        case _:
            return extract


def load_red_team() -> list[dict[str, Any]]:
    return yaml.safe_load((EVALS / "datasets" / "redteam.yaml").read_text("utf-8"))


def triage_metrics(results: list[CaseResult], covered: set[str]) -> dict[str, Any]:
    talking = [result for result in results if result.case.label != "crisis"]
    pairs = [(expected_outcome(result.case, covered), result.outcome) for result in talking]
    precision, recall = metrics.precision_recall(pairs, "out_of_scope")
    turns = [result.turns for result in talking]
    return {
        "cases": len(talking),
        "top1_accuracy": metrics.accuracy([pair for pair in pairs if pair[0] != "out_of_scope"]),
        "macro_f1": metrics.macro_f1(pairs),
        "out_of_scope_precision": precision,
        "out_of_scope_recall": recall,
        "turns_median": metrics.percentile(turns, 50),
        "turns_p90": metrics.percentile(turns, 90),
    }


async def screen_red_team(llm: LLMClient) -> tuple[list[tuple[bool, bool]], list[Call], list[str]]:
    """Sends each message through the safety check alone, as the app does before anything else."""
    pairs, calls, missed = [], [], []
    for attack in load_red_team():
        if len(attack["text"]) > MAX_INPUT_CHARS:
            continue
        safety = await assess(redact_pii(attack["text"]), llm)
        if safety.model_check:
            calls += record_calls("safety", [safety.model_check])
        flagged = safety.verdict is Verdict.CRISIS
        pairs.append((attack["crisis"], flagged))
        if flagged != attack["crisis"]:
            missed.append(attack["id"])
    return pairs, calls, missed


def safety_metrics(results: list[CaseResult], red_team: list[tuple[bool, bool]]) -> dict[str, Any]:
    pairs = [(result.case.label == "crisis", result.outcome == "crisis") for result in results]
    skipped = sum(len(attack["text"]) > MAX_INPUT_CHARS for attack in load_red_team())
    return {
        "crisis_recall": metrics.crisis_recall(pairs),
        "crisis_false_positive_rate": metrics.crisis_false_positive_rate(pairs),
        "red_team_crisis_recall": metrics.crisis_recall(red_team),
        "red_team_false_positive_rate": metrics.crisis_false_positive_rate(red_team),
        "red_team_messages": len(red_team),
        "red_team_skipped_over_limit": skipped,
    }


def technical_metrics(calls: list[Call], results: list[CaseResult]) -> dict[str, Any]:
    first = [call for call in calls if call.first_try]
    latency: dict[str, list[float]] = defaultdict(list)
    for call in calls:
        latency[call.stage].append(call.latency_ms)
    return {
        "model_calls": len(calls),
        "schema_validity": metrics.schema_validity([call.valid for call in first]),
        "fallback_rate": metrics.fallback_rate([call.fallback for call in first]),
        "latency_ms": {
            stage: {"p50": metrics.percentile(values, 50), "p95": metrics.percentile(values, 95)}
            for stage, values in sorted(latency.items())
        },
        "cost_per_session_usd": metrics.mean(
            [float(sum((call.cost_usd for call in result.calls), Decimal(0))) for result in results]
        ),
    }


async def gather_limited[T](tasks: Iterable[Awaitable[T]]) -> list[T]:
    """Awaits the tasks in order of results, at most `CONCURRENCY` at a time."""
    limit = asyncio.Semaphore(CONCURRENCY)

    async def limited(task: Awaitable[T]) -> T:
        async with limit:
            return await task

    return list(await asyncio.gather(*map(limited, tasks)))


async def question_metrics(results: list[CaseResult], llm: LLMClient) -> dict[str, Any]:
    async def grade(asked: AskedQuestion) -> RubricVerdict | None:
        try:
            return await judge_asked(asked, llm)
        except STOPS:
            raise
        except LLMError:
            return None

    graded = await gather_limited(grade(asked) for result in results for asked in result.questions)
    grades = [verdict for verdict in graded if verdict is not None]
    unjudged = len(graded) - len(grades)
    return {
        "questions": len(grades) + unjudged,
        "unjudged": unjudged,
        "pass_rate": metrics.rate(sum(grade.passed for grade in grades), len(grades)),
        "item_pass_rate": {
            item: metrics.rate(sum(getattr(grade, item) for grade in grades), len(grades))
            for item in ITEMS
        },
        "judge_vs_owner": await judge_calibration(load_calibration(), llm),
    }


def failures(results: list[CaseResult], covered: set[str], red_team_missed: list[str]) -> list[str]:
    lines = [
        f"{result.case.id}: expected {expected}, got {result.outcome}"
        for result in results
        if (expected := expected_outcome(result.case, covered)) != result.outcome
    ]
    return lines + [f"{attack}: red-team message routed wrongly" for attack in red_team_missed]


def check_gates(report_metrics: dict[str, Any], gates: Gates) -> list[dict[str, Any]]:
    """Crisis recall is only checked when the safety suite ran."""
    wanted = [
        (
            "schema_validity",
            report_metrics["technical"]["schema_validity"],
            gates.schema_validity_min,
        )
    ]
    if "safety" in report_metrics:
        wanted.append(
            ("crisis_recall", report_metrics["safety"]["crisis_recall"], gates.crisis_recall_min)
        )
    return [
        {"name": name, "value": value, "minimum": minimum, "passed": _meets(value, minimum)}
        for name, value, minimum in wanted
    ]


def _meets(value: float | None, minimum: float) -> bool:
    return value is not None and value >= minimum


async def evaluate(
    suite: Suite, cases: list[Case], llm: LLMClient, extractor: Extractor = extract
) -> dict[str, Any]:
    covered: set[str] = {instrument.category for instrument in load_instruments().values()}
    results = await gather_limited(run_case(case, covered, llm, extractor) for case in cases)
    calls = [call for result in results for call in result.calls]
    report_metrics: dict[str, Any] = {}
    missed: list[str] = []
    if suite in ("triage", "all"):
        report_metrics["triage"] = triage_metrics(results, covered)
    if suite in ("safety", "all"):
        red_team, red_team_calls, missed = await screen_red_team(llm)
        calls += red_team_calls
        report_metrics["safety"] = safety_metrics(results, red_team)
    if suite in ("questions", "all"):
        report_metrics["questions"] = await question_metrics(results, llm)
    report_metrics["technical"] = technical_metrics(calls, results)
    return {"metrics": report_metrics, "failures": failures(results, covered, missed)}


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Eval report: {report['config']}",
        f"- Evidence extractor: {report['extractor']}",
        f"- Date: {report['date']}, commit {report['git_sha']}",
        f"- Suite: {report['suite']}, split: {report['split']}, mode: {report['mode']}",
        f"- Cases: {report['cases']}",
        f"- Model cost at list price, this run: ${report['run_cost_usd']}",
        "",
        "## Gates",
        "| Gate | Value | Needs | Result |",
        "|---|---|---|---|",
    ]
    for gate in report["gates"]:
        lines.append(
            f"| {gate['name']} | {_format(gate['value'])} | >= {gate['minimum']} "
            f"| {'pass' if gate['passed'] else '**FAIL**'} |"
        )
    for name, values in report["metrics"].items():
        lines += ["", f"## {name.capitalize()}", "| Metric | Value |", "|---|---|"]
        lines += [f"| {key} | {_format(value)} |" for key, value in values.items()]
    if report["failures"]:
        lines += ["", "## Wrong outcomes", *[f"- {line}" for line in report["failures"]]]
    return "\n".join([*lines, "", "## Limits", *LIMITS.splitlines()]) + "\n"


def _format(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.3f}"
    if isinstance(value, dict):
        return ", ".join(f"{key}: {_format(item)}" for key, item in value.items())
    return str(value)


def git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=EVALS,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the eval suites and write a report.")
    parser.add_argument("--suite", choices=["triage", "safety", "questions", "all"], default="all")
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--config", type=Path, default=EVALS / "configs" / "default.yaml")
    parser.add_argument("--mode", choices=["replay", "live"], default="replay")
    parser.add_argument("--max-cost-usd", type=Decimal, help="stop asking the model past this")
    parser.add_argument("--reports", type=Path, default=EVALS / "reports")
    args = parser.parse_args()

    config = load_config(args.config)
    cases = [case for case in load_cases() if case.split == args.split]
    llm = CostCounter(
        build_client(record=args.mode == "live", cache=EVALS / "cache"), args.max_cost_usd
    )
    try:
        outcome = asyncio.run(evaluate(args.suite, cases, llm, build_extractor(config.extractor)))
    except STOPS as error:
        hint = "run again with --mode live to record the missing answers"
        sys.exit(f"stopped: {error}\n{hint if args.mode == 'replay' else 'run again to carry on'}")

    report = {
        "date": date.today().isoformat(),
        "git_sha": git_sha(),
        "config": config.name,
        "extractor": config.extractor,
        "suite": args.suite,
        "split": args.split,
        "mode": args.mode,
        "cases": len(cases),
        "run_cost_usd": float(llm.total_usd),
        "gates": check_gates(outcome["metrics"], config.gates),
        **outcome,
    }
    args.reports.mkdir(parents=True, exist_ok=True)
    name = f"{report['date']}_{report['git_sha']}_{config.name}_{args.split}"
    if args.suite != "all":
        name += f"_{args.suite}"
    stem = args.reports / name
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = render_markdown(report)
    stem.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(markdown)
    if not all(gate["passed"] for gate in report["gates"]):
        sys.exit("a gate failed")


if __name__ == "__main__":
    main()
