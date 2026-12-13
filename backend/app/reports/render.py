"""Builds the stored report from reviewed templates, one per questionnaire."""

import re
from collections.abc import Sequence
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from app.domain.models import Helpline, ReportSection
from app.instruments.registry import Instrument
from app.instruments.scoring import ScoreResult

# The output is Markdown that the PDF escapes itself, so HTML escaping would show up as text.
templates = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("templates")),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_report(
    instrument: Instrument,
    scored: ScoreResult,
    *,
    helplines: Sequence[Helpline] = (),
    reflection: str | None = None,
) -> str:
    return templates.get_template(f"{instrument.id}.md.j2").render(
        instrument=instrument,
        score=scored.total,
        band=scored.band,
        helplines=helplines,
        reflection=reflection,
    )


def parse_sections(report: str) -> list[ReportSection]:
    _, *parts = re.split(r"^## (.+)$", report, flags=re.MULTILINE)
    return [
        ReportSection(heading=heading, body=body.strip())
        for heading, body in zip(parts[::2], parts[1::2], strict=True)
    ]
